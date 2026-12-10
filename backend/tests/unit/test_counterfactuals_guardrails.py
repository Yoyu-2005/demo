from dataclasses import replace
from datetime import date

import pytest

from app.ai import templates
from app.ai.guardrails import is_grounded
from app.core.money import format_inr
from app.services import counterfactuals
from app.services.rules_engine.engine import LineInput, evaluate

from .test_rules_engine import ALL_DOCS, TODAY, claim, policy

DOCS = set(ALL_DOCS)


def run(p=None, c=None, docs=DOCS):
    p, c = p or policy(), c or claim()
    decision = evaluate(p, c, docs, TODAY)
    return decision, counterfactuals.generate(p, c, set(docs), TODAY, decision)


def test_zero_dep_delta_on_the_golden_claim():
    _, results = run()

    assert [r["change"] for r in results] == ["ADD_ZERO_DEP"]
    assert results[0]["delta_paise"] == 1_450_000
    assert results[0]["new_payable_paise"] == 8_300_000
    assert "₹14,500" in results[0]["message"]


def test_nothing_when_nothing_changes():
    assert run(policy(addons=("ZERO_DEP",)))[1] == []
    glass = claim(lines=(LineInput("windscreen", "GLASS", 1_000_000),))
    assert run(c=glass)[1] == []


def test_last_missing_document_enables_fast_track():
    small = claim(lines=(LineInput("labour", "LABOUR", 1_000_000),))
    _, results = run(c=small, docs={"REPAIR_INVOICE"})

    assert results[0]["change"] == "ADD_DOCUMENT:DRIVING_LICENCE"
    assert "fast-track" in results[0]["message"]


def test_large_claim_gets_no_fast_track_promise():
    _, results = run(docs={"REPAIR_INVOICE"})
    document = next(r for r in results if r["change"].startswith("ADD_DOCUMENT"))
    assert "fast-track" not in document["message"]


def test_two_missing_documents_are_not_a_single_change():
    _, results = run(docs=set())
    assert not any(r["change"].startswith("ADD_DOCUMENT") for r in results)


@pytest.mark.parametrize(("incident", "wording"), [(date(2025, 12, 20), "on or after 1 Jan 2026"),
                                                   (date(2026, 6, 10), "on or before 31 May 2026")])  # fmt: skip
def test_inactive_policy_shows_the_valid_range(incident, wording):
    p = policy(end_date=date(2026, 5, 31)) if incident.year == 2026 else policy()
    _, results = run(p, claim(incident_date=incident))

    change = next(r for r in results if r["change"] == "CHANGE_INCIDENT_DATE")
    assert wording in change["message"]
    assert change["new_payable_paise"] > 0


def test_excluded_cause_has_no_way_around():
    _, results = run(c=claim(cause="RACING"), docs=set())
    assert results == []


@pytest.mark.parametrize(
    ("paise", "text"),
    [
        (0, "₹0"),
        (99_900, "₹999"),
        (6_850_000, "₹68,500"),
        (60_000_000, "₹6,00,000"),
        (1_234_567_850, "₹1,23,45,678.50"),
    ],
)
def test_indian_money_formatting(paise, text):
    assert format_inr(paise) == text


def golden_data():
    decision, changes = run()
    return decision.to_dict(), changes


@pytest.mark.parametrize("lang", ["en", "hi", "kn"])
def test_templates_pass_their_own_guardrail(lang):
    decision, changes = golden_data()
    text = templates.explanation(decision, changes, lang)

    assert "₹68,500" in text and "₹14,500" in text
    assert is_grounded(text, decision, changes)


@pytest.mark.parametrize(
    "text",
    [
        "You will get ₹68,500 after a ₹14,500 deduction.",
        "Payable: Rs. 68500 from 85,000.",
        "देय राशि ₹६८,५०० है।",
        "Your claim was reviewed on 5 June 2026.",
    ],
)
def test_guardrail_accepts_grounded_text(text):
    assert is_grounded(text, *golden_data())


@pytest.mark.parametrize(
    "text",
    [
        "You will get ₹70,000.",
        "You will get INR 69000",
        "You will receive 72,500 soon.",
        "We will pay 99999 rupees.",
        "The amount is 12345.",
        "You get about 1 lakh.",
        "आपको ₹७०,००० मिलेंगे।",
        "",
    ],
)
def test_guardrail_rejects_invented_amounts(text):
    assert not is_grounded(text, *golden_data())


def test_templates_cover_rejection_final_amount_and_missing_documents():
    rejected = evaluate(policy(), claim(cause="RACING"), set(), TODAY).to_dict()
    assert "excluded" in templates.explanation(rejected, [], "en")
    assert "not approved" in templates.explanation(rejected | {"final_status": "REJECTED"}, [], "en")

    decision, _ = golden_data()
    final = decision | {"final_status": "APPROVED", "final_payable_paise": 8_500_000}
    assert "approved amount is ₹85,000" in templates.explanation(final, [], "en")

    missing = evaluate(policy(), replace(claim(), claimed_paise=None), set(), TODAY).to_dict()
    assert "repair invoice, driving licence" in templates.explanation(missing, [], "en")
