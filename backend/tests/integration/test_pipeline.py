"""Upload -> submit -> processing -> adjuster, end to end with the mock provider."""

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.models import Claim
from app.seed import sample_docs
from app.services import processing
from tests.integration.helpers import FORBIDDEN_FOR_CUSTOMERS, claim_payload, create_claim

CLAIMS = "/api/v1/claims"
ADJUSTER = "/api/v1/adjuster/claims"


@pytest.fixture
def samples() -> Path:
    return sample_docs.generate(get_settings().sample_docs_dir)


def upload(client, headers, claim_id, doc_type, data, mime="application/pdf", name="scan.pdf"):
    return client.post(
        f"{CLAIMS}/{claim_id}/documents",
        data={"doc_type": doc_type},
        files={"file": (name, data, mime)},
        headers=headers,
    )


def file_claim(client, headers, seeded, samples, invoice="invoice_clean.pdf", **payload):
    claim = create_claim(client, headers, claim_payload(seeded, **payload))
    for doc_type, name in (("REPAIR_INVOICE", invoice), ("DRIVING_LICENCE", "dl_sample.pdf")):
        response = upload(client, headers, claim["id"], doc_type, (samples / name).read_bytes(), name=name)
        assert response.status_code == 201, response.text
    assert client.post(f"{CLAIMS}/{claim['id']}/submit", headers=headers).status_code == 200
    return claim["id"]


def get(client, headers, claim_id):
    return client.get(f"{CLAIMS}/{claim_id}", headers=headers).json()


def test_golden_happy_path(client, login, seeded, samples):
    customer, adjuster = login(), login("arjun@demo.in")
    claim_id = file_claim(client, customer, seeded, samples)

    claim = get(client, adjuster, claim_id)
    assert claim["status"] == "UNDER_REVIEW"  # above the ₹50,000 auto-approval cap
    assert claim["payable_paise"] == 6_850_000
    assert (claim["risk_score"], claim["risk_level"]) == (0, "LOW")
    assert {c["status"] for c in claim["consistency"]} == {"PASS"}
    assert claim["ai_recommendation"]["recommendation"] == "PARTIAL"
    assert claim["counterfactuals"][0]["delta_paise"] == 1_450_000
    assert claim["documents"][0]["extraction_status"] == "DONE"
    assert claim["sla_due_at"]
    events = client.get(f"{CLAIMS}/{claim_id}/events", headers=customer).json()
    assert [e["to_status"] for e in events] == ["DRAFT", "SUBMITTED", "AI_PROCESSING", "UNDER_REVIEW"]


def test_small_claim_without_typed_items_is_auto_approved_from_the_invoice(client, login, seeded, tmp_path, samples):
    customer = login()
    small = sample_docs.render_pdf("REPAIR_INVOICE", {"invoice_number": "S-1"})
    fields = dict(sample_docs.sample_set(sample_docs.clock.today())["invoice_clean.pdf"][1])
    fields["line_items"] = [{"description": "Labour", "category": "LABOUR", "amount_paise": 1_000_000}]
    fields["total_paise"] = 1_000_000
    _register(samples, small, "REPAIR_INVOICE", fields)

    claim = create_claim(client, customer, claim_payload(seeded, line_items=[]))
    upload(client, customer, claim["id"], "REPAIR_INVOICE", small)
    upload(client, customer, claim["id"], "DRIVING_LICENCE", (samples / "dl_sample.pdf").read_bytes())
    client.post(f"{CLAIMS}/{claim['id']}/submit", headers=customer)

    result = get(client, customer, claim["id"])
    assert result["status"] == "AUTO_APPROVED"
    assert result["payable_paise"] == 800_000
    assert [i["source"] for i in result["line_items"]] == ["AI"]


def _register(folder: Path, data: bytes, doc_type: str, fields: dict) -> None:
    import hashlib
    import json

    path = folder / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest[hashlib.sha256(data).hexdigest()] = {
        "doc_type": doc_type,
        "fields": fields,
        "confidence": {k: 0.9 for k in fields},
    }
    path.write_text(json.dumps(manifest))


def test_mismatch_is_flagged_but_customer_sees_only_a_neutral_note(client, login, seeded, samples):
    customer, adjuster = login(), login("arjun@demo.in")
    claim_id = file_claim(client, customer, seeded, samples, invoice="invoice_mismatch.pdf")

    theirs = get(client, adjuster, claim_id)
    assert theirs["risk_score"] == 25 and theirs["risk_level"] == "MEDIUM"
    vehicle = [c for c in theirs["consistency"] if c["check"] == "VEHICLE_REG"][0]
    assert (vehicle["status"], vehicle["value_b"]) == ("FAIL", "KA01AB1284")

    response = client.get(f"{CLAIMS}/{claim_id}", headers=customer)
    assert response.json()["verification_notes"] == ["We need to verify the vehicle number on your repair invoice."]
    events = client.get(f"{CLAIMS}/{claim_id}/events", headers=customer).text
    for key in FORBIDDEN_FOR_CUSTOMERS:
        assert f'"{key}"' not in response.text
    assert "risk" not in events.lower()


def test_duplicate_document_on_another_claim_raises_risk(client, login, seeded, samples):
    customer, adjuster = login(), login("arjun@demo.in")
    file_claim(client, customer, seeded, samples)
    second = file_claim(client, customer, seeded, samples)

    signals = {s["signal"] for s in get(client, adjuster, second)["risk_breakdown"]}
    assert "DUPLICATE_DOCUMENT" in signals


def test_adjuster_decision_with_optimistic_locking(client, login, seeded, samples):
    customer, adjuster = login(), login("arjun@demo.in")
    claim_id = file_claim(client, customer, seeded, samples)
    version = get(client, adjuster, claim_id)["version"]
    url = f"{ADJUSTER}/{claim_id}/decision"
    body = {"decision": "PARTIAL", "approved_paise": 6_850_000, "reason": "Matches the survey.", "version": version}

    def code(response):
        return response.status_code, response.json()["error"]["code"]

    assert code(client.post(url, json=body | {"version": version - 1}, headers=adjuster)) == (409, "STALE_VERSION")
    assert client.post(url, json=body | {"reason": "  short  "}, headers=adjuster).status_code == 422
    assert code(client.post(url, json=body | {"approved_paise": None}, headers=adjuster))[1] == "AMOUNT_REQUIRED"
    assert code(client.post(url, json=body | {"approved_paise": 9_000_000}, headers=adjuster))[1] == "INVALID_AMOUNT"
    assert code(client.post(url, json=body | {"decision": "APPROVE"}, headers=adjuster))[1] == "INVALID_AMOUNT"
    assert code(client.post(url, json=body | {"decision": "REJECT"}, headers=adjuster))[1] == "INVALID_AMOUNT"
    assert client.post(url, json=body, headers=customer).status_code == 403

    # Reading AI texts caches them without invalidating the adjuster's version.
    assert client.get(f"{ADJUSTER}/{claim_id}/summary", headers=adjuster).status_code == 200
    assert client.get(f"{CLAIMS}/{claim_id}/explanation", headers=customer).status_code == 200

    done = client.post(url, json=body, headers=adjuster)
    assert done.status_code == 200, done.text
    result = done.json()
    assert (result["status"], result["payable_paise"], result["ai_overridden"]) == (
        "PARTIALLY_APPROVED", 6_850_000, False,
    )  # fmt: skip
    assert result["decision_reason"] == "Matches the survey." and result["sla_due_at"] is None

    # Someone still holding the old version is told to reload.
    assert code(client.post(url, json=body, headers=adjuster)) == (409, "STALE_VERSION")
    again = client.post(url, json=body | {"version": result["version"]}, headers=adjuster)
    assert code(again) == (409, "INVALID_TRANSITION")

    settle = f"{ADJUSTER}/{claim_id}/settle"
    assert code(client.post(settle, json={"version": version}, headers=adjuster))[1] == "STALE_VERSION"
    assert client.post(settle, headers=adjuster).json()["status"] == "SETTLED"
    assert code(client.post(settle, headers=adjuster))[1] == "INVALID_TRANSITION"


@pytest.mark.parametrize(
    ("body", "status", "payable", "overridden"),
    [
        ({"decision": "APPROVE"}, "APPROVED", 8_500_000, True),
        ({"decision": "REJECT"}, "REJECTED", 0, True),
        ({"decision": "PARTIAL", "approved_paise": 5_000_000}, "PARTIALLY_APPROVED", 5_000_000, True),
    ],
)
def test_overriding_the_recommendation_is_recorded(client, login, seeded, samples, body, status, payable, overridden):
    adjuster = login("arjun@demo.in")
    claim_id = file_claim(client, login(), seeded, samples)
    version = get(client, adjuster, claim_id)["version"]

    result = client.post(
        f"{ADJUSTER}/{claim_id}/decision",
        json=body | {"reason": "Reviewed with the garage.", "version": version},
        headers=adjuster,
    ).json()

    assert (result["status"], result["payable_paise"], result["ai_overridden"]) == (status, payable, overridden)
    text = client.get(f"{CLAIMS}/{claim_id}/explanation", headers=adjuster).json()["text"]
    assert ("not approved" in text) == (status == "REJECTED")


def test_request_info_then_resubmit_reruns_the_pipeline(client, login, seeded, samples):
    customer, adjuster = login(), login("arjun@demo.in")
    claim_id = file_claim(client, customer, seeded, samples)
    version = get(client, adjuster, claim_id)["version"]

    asked = client.post(
        f"{ADJUSTER}/{claim_id}/request-info",
        json={"documents_needed": ["RC"], "message": "Please upload your RC.", "version": version},
        headers=adjuster,
    )
    assert asked.json()["status"] == "NEEDS_INFO"
    assert get(client, customer, claim_id)["requested_documents"] == {
        "types": ["RC"], "message": "Please upload your RC.",
    }  # fmt: skip

    client.post(f"{CLAIMS}/{claim_id}/submit", headers=customer)
    assert get(client, customer, claim_id)["status"] == "NEEDS_INFO"  # still not uploaded

    upload(client, customer, claim_id, "RC", (samples / "rc_sample.pdf").read_bytes())
    client.post(f"{CLAIMS}/{claim_id}/submit", headers=customer)
    result = get(client, customer, claim_id)
    assert result["status"] == "UNDER_REVIEW"
    assert result["requested_documents"] is None


def test_missing_fir_needs_info(client, login, seeded, samples):
    customer = login()
    items = [{"description": "Engine", "category": "METAL", "amount_paise": 15_000_000}]
    claim_id = file_claim(client, customer, seeded, samples, line_items=items)

    result = get(client, customer, claim_id)
    assert result["status"] == "NEEDS_INFO"
    assert result["requested_documents"]["types"] == ["FIR"]
    assert result["counterfactuals"][-1]["change"] == "ADD_DOCUMENT:FIR"


def test_explanations_are_cached_per_language_and_grounded(client, login, seeded, samples):
    customer = login()
    claim_id = file_claim(client, customer, seeded, samples)
    url = f"{CLAIMS}/{claim_id}/explanation"

    for lang in ("en", "hi", "kn"):
        body = client.get(url, params={"lang": lang}, headers=customer).json()
        assert "₹68,500" in body["text"] and body["source"] == "template"
        assert client.get(url, params={"lang": lang}, headers=customer).json() == body
    assert client.get(url, params={"lang": "fr"}, headers=customer).status_code == 422
    assert client.get(url, headers=login("rahul@demo.in")).status_code == 404


def test_explanation_needs_an_assessed_claim(client, login, seeded):
    customer = login()
    claim = create_claim(client, customer, claim_payload(seeded))
    response = client.get(f"{CLAIMS}/{claim['id']}/explanation", headers=customer)
    assert response.json()["error"]["code"] == "NOT_ASSESSED"


def test_ungrounded_ai_text_is_replaced_by_the_template(client, login, seeded, samples, monkeypatch):
    from app.ai.mock import MockProvider

    monkeypatch.setattr(MockProvider, "explain_decision", lambda *a: "You will receive ₹9,99,999!")
    monkeypatch.setattr(MockProvider, "summarize_for_adjuster", lambda *a: "Pay ₹9,99,999.")
    customer, adjuster = login(), login("arjun@demo.in")
    claim_id = file_claim(client, customer, seeded, samples)

    text = client.get(f"{CLAIMS}/{claim_id}/explanation", headers=customer).json()["text"]
    summary = client.get(f"{ADJUSTER}/{claim_id}/summary", headers=adjuster).json()["summary"]

    assert "9,99,999" not in text + summary
    assert "₹68,500" in text and "₹68,500" in summary
    assert client.get(f"{ADJUSTER}/{claim_id}/summary", headers=adjuster).json()["summary"] == summary


def test_pipeline_failure_sends_the_claim_to_a_person(client, login, seeded, samples, monkeypatch):
    def boom(*args):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(processing.risk, "assess", boom)
    customer = login()
    claim_id = file_claim(client, customer, seeded, samples)

    result = get(client, customer, claim_id)
    assert result["status"] == "UNDER_REVIEW"
    note = client.get(f"{CLAIMS}/{claim_id}/events", headers=customer).json()[-1]["note"]
    assert "specialist" in note and "kaboom" not in note


def test_extraction_failure_is_recorded_and_never_auto_approves(client, login, seeded, samples, monkeypatch, db):
    from app.ai.mock import MockProvider

    def boom(*args):
        raise RuntimeError("no model")

    monkeypatch.setattr(MockProvider, "extract_document", boom)
    customer = login()
    claim_id = file_claim(client, customer, seeded, samples)

    claim = db.get(Claim, claim_id)
    assert claim.status == "UNDER_REVIEW"
    assert {d.extraction_status for d in claim.documents} == {"FAILED"}


def test_processing_ignores_claims_that_are_not_submitted(db):
    processing.process_claim(12345)
    assert db.query(Claim).count() == 0
