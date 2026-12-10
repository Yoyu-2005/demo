"""Auto-approval and the AI recommendation (AGENTS.md §9). Deterministic: no LLM involved."""

from app.services.rules_engine.engine import load_config

RECOMMENDATIONS = {"APPROVED": "APPROVE", "PARTIALLY_APPROVED": "PARTIAL", "REJECTED": "REJECT"}


def route(
    *,
    claim_type: str,
    payable_paise: int,
    hard_failures: bool,
    missing_documents: list[str],
    checks: list[dict],
    risk_score: int,
    needs_human: bool = False,
) -> str:
    """`needs_human` is set when an adjuster has already stepped in or extraction failed."""
    if missing_documents:
        return "NEEDS_INFO"
    limits = load_config()["auto_approval"]
    auto = (
        not hard_failures
        and not needs_human
        and all(check["status"] == "PASS" for check in checks)
        and risk_score < limits["risk_score_below"]
        and 0 < payable_paise <= limits["max_payable_paise"]
        and claim_type != "THEFT"
    )
    return "AUTO_APPROVED" if auto else "UNDER_REVIEW"


def recommend(decision: dict, risk_level: str, checks: list[dict]) -> dict[str, str]:
    reasons = []
    if decision["hard_rule_failures"]:
        reasons.append("; ".join(f["message"] for f in decision["hard_rule_failures"]))
    elif decision["outcome"] == "REJECTED":
        reasons.append("Nothing is payable after depreciation and the deductible.")
    elif decision["outcome"] == "PARTIALLY_APPROVED":
        reasons.append("Depreciation or the deductible reduces the claimed amount.")
    else:
        reasons.append("The full claimed amount is covered.")
    if any(c["check"] == "LICENCE_VALIDITY" and c["status"] == "FAIL" for c in checks):
        reasons.append("Check the driving licence: it had expired on the incident date.")
    if any(c["status"] != "PASS" for c in checks):
        reasons.append("Resolve the document checks before deciding.")
    if risk_level != "LOW":
        reasons.append(f"Risk is {risk_level}: verify before paying.")
    return {"recommendation": RECOMMENDATIONS[decision["outcome"]], "reason": " ".join(reasons)}
