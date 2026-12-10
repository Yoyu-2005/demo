"""Counterfactual explanations (AGENTS.md §8): re-run the engine with exactly one change."""

from dataclasses import replace
from datetime import date

from app.core.money import format_date, format_inr
from app.services.rules_engine.engine import (
    ZERO_DEP,
    ClaimInput,
    Decision,
    PolicyInput,
    evaluate,
    load_config,
)

DOCUMENT_LABELS = {
    "REPAIR_INVOICE": "repair invoice",
    "DRIVING_LICENCE": "driving licence",
    "FIR": "FIR",
    "RC": "registration certificate",
}


def is_fast_track_eligible(decision: Decision, claim_type: str) -> bool:
    return (
        not decision.hard_rule_failures
        and not decision.missing_documents
        and 0 < decision.payable_paise <= load_config()["auto_approval"]["max_payable_paise"]
        and claim_type != "THEFT"
    )


def _entry(change: str, new: Decision, old: Decision, message: str) -> dict:
    return {
        "change": change,
        "new_outcome": new.outcome,
        "new_payable_paise": new.payable_paise,
        "delta_paise": new.payable_paise - old.payable_paise,
        "message": message,
    }


def _differs(new: Decision, old: Decision) -> bool:
    return (new.outcome, new.payable_paise) != (old.outcome, old.payable_paise)


def generate(
    policy: PolicyInput, claim: ClaimInput, documents_present: set[str], today: date, decision: Decision
) -> list[dict]:
    results = []

    if ZERO_DEP not in policy.addons:
        new = evaluate(replace(policy, addons=(*policy.addons, ZERO_DEP)), claim, documents_present, today)
        if _differs(new, decision):
            delta = new.payable_paise - decision.payable_paise
            message = (
                f"With the zero-depreciation add-on you would get +{format_inr(delta)} "
                f"({format_inr(new.payable_paise)} in total)."
            )
            results.append(_entry("ADD_ZERO_DEP", new, decision, message))

    if not decision.hard_rule_failures:  # no document can rescue a hard rejection
        for doc_type in decision.missing_documents:
            new = evaluate(policy, claim, documents_present | {doc_type}, today)
            if new.missing_documents:
                continue  # one upload alone changes nothing
            label = DOCUMENT_LABELS[doc_type]
            if is_fast_track_eligible(new, claim.type):
                message = f"Upload your {label} and this claim becomes eligible for fast-track approval."
            else:
                message = f"Upload your {label} and we can start reviewing your claim."
            results.append(_entry(f"ADD_DOCUMENT:{doc_type}", new, decision, message))

    if any(failure.code == "POLICY_INACTIVE" for failure in decision.hard_rule_failures):
        too_early = claim.incident_date < policy.start_date
        nearest = min(policy.start_date if too_early else policy.end_date, today)
        new = evaluate(policy, replace(claim, incident_date=nearest), documents_present, today)
        if _differs(new, decision):
            side = (
                f"on or after {format_date(policy.start_date)}"
                if too_early
                else f"on or before {format_date(policy.end_date)}"
            )
            message = f"If the incident date is {side}, the policy covers it - edit the date if this was a typo."
            results.append(_entry("CHANGE_INCIDENT_DATE", new, decision, message))

    return results
