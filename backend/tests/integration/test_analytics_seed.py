from app.models import Claim
from app.models.enums import ClaimStatus
from app.seed import seed as seed_module
from app.seed.claims import GOLDEN_DESCRIPTION, MISMATCH_DESCRIPTION, SEED_CLAIMS
from tests.integration.helpers import GOLDEN_ITEMS, claim_payload, create_claim

URL = "/api/v1/analytics/summary"
CLAIMS = "/api/v1/claims"


def test_analytics_on_a_small_fixture(client, login, seeded):
    customer, adjuster = login(), login("arjun@demo.in")
    empty = client.get(URL, headers=adjuster).json()
    assert empty["total_claims"] == 0 and empty["auto_approval_rate"] is None
    assert empty["avg_turnaround_hours"] is None and empty["ai_agreement_rate"] is None
    assert len(empty["claims_per_day"]) == 60

    def submit(claim, docs=("REPAIR_INVOICE", "DRIVING_LICENCE")):
        for doc_type in docs:
            files = {"file": ("a.pdf", b"%PDF-" + f"{claim['id']}{doc_type}".encode(), "application/pdf")}
            client.post(f"{CLAIMS}/{claim['id']}/documents", data={"doc_type": doc_type}, files=files,
                        headers=customer)  # fmt: skip
        client.post(f"{CLAIMS}/{claim['id']}/submit", headers=customer)

    create_claim(client, customer, claim_payload(seeded))  # stays a draft
    waiting = create_claim(client, customer, claim_payload(seeded, line_items=GOLDEN_ITEMS))
    submit(waiting, docs=())  # NEEDS_INFO
    decided = create_claim(client, customer, claim_payload(seeded))
    submit(decided)  # unreadable documents -> UNDER_REVIEW
    version = client.get(f"{CLAIMS}/{decided['id']}", headers=adjuster).json()["version"]
    client.post(
        f"/api/v1/adjuster/claims/{decided['id']}/decision",
        json={"decision": "PARTIAL", "approved_paise": 6_850_000, "reason": "Checked by phone.", "version": version},
        headers=adjuster,
    )

    result = client.get(URL, headers=adjuster).json()

    assert result["total_claims"] == 2
    assert result["counts_by_status"]["DRAFT"] == 1
    assert result["counts_by_status"]["NEEDS_INFO"] == 1
    assert result["counts_by_status"]["PARTIALLY_APPROVED"] == 1
    assert result["auto_approval_rate"] == 0
    assert result["ai_agreement_rate"] == 1
    assert result["avg_turnaround_hours"] == 0
    assert result["total_payout_paise"] == 6_850_000
    assert sum(day["count"] for day in result["claims_per_day"]) == 2
    assert result["claims_per_day"][-1]["count"] == 2
    reasons = {r["reason"]: r["count"] for r in result["top_reasons"]}
    assert reasons["Compulsory deductible"] == 2
    assert client.get(URL, headers=customer).status_code == 403


def test_full_seed_covers_the_demo_and_is_idempotent(client, db):
    from app.seed import sample_docs

    sample_docs.generate()
    assert seed_module.seed(db) == len(SEED_CLAIMS) == 25
    assert seed_module.seed(db) == 0

    claims = db.query(Claim).all()
    assert {c.status for c in claims} == {s.value for s in ClaimStatus}
    by_description = {c.description: c for c in claims}
    golden = by_description[GOLDEN_DESCRIPTION]
    assert (golden.status, golden.claimed_paise, golden.payable_paise) == ("PARTIALLY_APPROVED", 8_500_000, 6_850_000)
    assert golden.user.email == "priya@demo.in" and golden.counterfactuals[0]["delta_paise"] == 1_450_000
    mismatch = by_description[MISMATCH_DESCRIPTION]
    assert (mismatch.status, mismatch.risk_level) == ("UNDER_REVIEW", "HIGH")
    assert any(c["value_b"] == "KA01AB1284" for c in mismatch.consistency)
    assert any(c.ai_overridden for c in claims)
    assert any(c.type == "THEFT" and c.status == "UNDER_REVIEW" for c in claims)
    assert any(c.status == "NEEDS_INFO" and "FIR" in c.decision["missing_documents"] for c in claims)
    assert any(
        c.status == "REJECTED" and c.decision["hard_rule_failures"][0]["code"] == "POLICY_INACTIVE" for c in claims
    )
    # Every stage the seed expects is where the real rules actually put it.
    for spec in SEED_CLAIMS:
        events = [e.to_status for e in by_description[spec.description].events]
        assert not spec.stage or spec.stage in events

    token = client.post("/api/v1/auth/login", json={"email": "arjun@demo.in", "password": "Demo@1234"})
    headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
    summary = client.get(URL, headers=headers).json()
    assert 0 < summary["auto_approval_rate"] < 1 and 0 < summary["ai_agreement_rate"] < 1
    queue = client.get(CLAIMS, params={"sort": "risk", "status": "UNDER_REVIEW"}, headers=headers).json()
    assert queue["items"][0]["risk_level"] == "HIGH"
