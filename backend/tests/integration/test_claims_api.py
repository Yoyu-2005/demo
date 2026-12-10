from tests.integration.helpers import FORBIDDEN_FOR_CUSTOMERS, claim_payload, create_claim

CLAIMS = "/api/v1/claims"


def test_policies_are_scoped_to_the_owner(client, login, seeded):
    headers = login()
    page = client.get("/api/v1/policies", headers=headers).json()

    assert page["total"] == 2
    assert {p["policy_number"] for p in page["items"]} == {"CC-MC-100001", "CC-MC-100002"}
    assert all(p["is_active"] for p in page["items"])
    own = seeded["policies"]["CC-MC-100001"]
    assert client.get(f"/api/v1/policies/{own}", headers=headers).status_code == 200
    other = seeded["policies"]["CC-MC-100003"]
    response = client.get(f"/api/v1/policies/{other}", headers=headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "POLICY_NOT_FOUND"


def test_estimate_is_a_dry_run(client, login, seeded):
    headers = login()
    payload = claim_payload(seeded)
    payload.pop("description")

    response = client.post("/api/v1/estimate", json=payload, headers=headers)

    assert response.status_code == 200
    assert response.json()["decision"]["payable_paise"] == 6_850_000
    assert client.get(CLAIMS, headers=headers).json()["total"] == 0


def test_cannot_estimate_or_claim_on_someone_elses_policy(client, login, seeded):
    headers = login()
    payload = claim_payload(seeded, number="CC-MC-100003")

    assert client.post("/api/v1/estimate", json=payload, headers=headers).status_code == 404
    assert client.post(CLAIMS, json=payload, headers=headers).status_code == 404


def test_create_update_submit_and_timeline(client, login, seeded):
    headers = login()
    claim = create_claim(client, headers, claim_payload(seeded, line_items=[]))
    assert claim["status"] == "DRAFT" and claim["claim_number"].startswith("CLM-")
    url = f"{CLAIMS}/{claim['id']}"

    empty = client.post(f"{url}/submit", headers=headers)
    assert empty.status_code == 422 and empty.json()["error"]["code"] == "NOTHING_TO_CLAIM"

    patched = client.patch(url, json={"line_items": claim_payload(seeded)["line_items"]}, headers=headers).json()
    assert patched["claimed_paise"] == 8_500_000
    assert patched["version"] > claim["version"]

    submitted = client.post(f"{url}/submit", headers=headers)
    assert submitted.status_code == 200, submitted.text

    events = client.get(f"{url}/events", headers=headers).json()
    assert [e["to_status"] for e in events] == ["DRAFT", "SUBMITTED", "AI_PROCESSING", "NEEDS_INFO"]

    for doc_type in ("REPAIR_INVOICE", "DRIVING_LICENCE"):
        files = {"file": ("scan.pdf", b"%PDF-1.4 " + doc_type.encode(), "application/pdf")}
        assert client.post(f"{url}/documents", data={"doc_type": doc_type}, files=files, headers=headers).is_success
    assert client.post(f"{url}/submit", headers=headers).status_code == 200
    assert client.get(url, headers=headers).json()["status"] == "UNDER_REVIEW"

    again = client.post(f"{url}/submit", headers=headers)
    assert again.status_code == 409 and again.json()["error"]["code"] == "INVALID_TRANSITION"
    locked = client.patch(url, json={"description": "changed"}, headers=headers)
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "CLAIM_NOT_EDITABLE"


def test_declared_amount_overrides_and_can_be_cleared(client, login, seeded):
    headers = login()
    claim = create_claim(client, headers, claim_payload(seeded, claimed_paise=9_000_000))
    assert claim["claimed_paise"] == 9_000_000

    cleared = client.patch(f"{CLAIMS}/{claim['id']}", json={"claimed_paise": None}, headers=headers).json()
    assert cleared["claimed_paise"] == 8_500_000


def test_another_customers_claim_is_404_everywhere(client, login, seeded):
    claim = create_claim(client, login(), claim_payload(seeded))
    other = login("rahul@demo.in")
    url = f"{CLAIMS}/{claim['id']}"

    for response in (
        client.get(url, headers=other),
        client.get(f"{url}/events", headers=other),
        client.patch(url, json={"description": "x"}, headers=other),
        client.post(f"{url}/submit", headers=other),
    ):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CLAIM_NOT_FOUND"
    assert client.get(CLAIMS, headers=other).json()["total"] == 0


def test_customer_and_adjuster_views_differ(client, login, seeded):
    customer = login()
    claim = create_claim(client, customer, claim_payload(seeded))
    url = f"{CLAIMS}/{claim['id']}"
    client.post(f"{url}/submit", headers=customer)

    mine = client.get(url, headers=customer)
    listed = client.get(CLAIMS, headers=customer)
    for key in FORBIDDEN_FOR_CUSTOMERS:
        assert f'"{key}"' not in mine.text
        assert f'"{key}"' not in listed.text
        assert key not in claim

    adjuster = login("arjun@demo.in")
    theirs = client.get(url, headers=adjuster).json()
    assert {"risk_score", "risk_breakdown", "consistency", "ai_recommendation", "customer"} <= theirs.keys()
    assert theirs["customer"]["email"] == "priya@demo.in"
    row = client.get(CLAIMS, headers=adjuster).json()["items"][0]
    assert row["customer_name"] == "Priya Sharma" and "risk_score" in row


def test_adjuster_cannot_use_customer_actions(client, login, seeded):
    adjuster = login("arjun@demo.in")
    response = client.post(CLAIMS, json=claim_payload(seeded), headers=adjuster)
    assert response.status_code == 403


def test_pagination_filters_and_search(client, login, seeded):
    headers = login()
    created = [create_claim(client, headers, claim_payload(seeded)) for _ in range(3)]

    page = client.get(CLAIMS, params={"page": 2, "page_size": 2}, headers=headers).json()
    assert (page["total"], page["page"], page["page_size"], len(page["items"])) == (3, 2, 2, 1)
    assert page["items"][0]["id"] == created[0]["id"]

    oldest = client.get(CLAIMS, params={"sort": "oldest"}, headers=headers).json()["items"]
    assert [c["id"] for c in oldest] == [c["id"] for c in created]

    def total(**params):
        return client.get(CLAIMS, params=params, headers=headers).json()["total"]

    assert total(status="DRAFT") == 3 and total(status="SETTLED") == 0
    assert total(type="THEFT") == 0
    assert total(q=created[1]["claim_number"]) == 1
    assert total(q="%") == 0
    assert total(risk="HIGH") == 3  # ignored for customers
    adjuster = login("arjun@demo.in")
    assert client.get(CLAIMS, params={"risk": "HIGH"}, headers=adjuster).json()["total"] == 0
    for params in ({"page_size": 101}, {"page": 0}):
        assert client.get(CLAIMS, params=params, headers=headers).status_code == 422


def test_seed_is_idempotent(db):
    from app.models import Policy, User
    from app.seed import seed as seed_module

    seed_module.seed(db)
    counts = (db.query(User).count(), db.query(Policy).count())
    seed_module.seed(db)
    assert (db.query(User).count(), db.query(Policy).count()) == counts
