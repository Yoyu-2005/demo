"""Plain-language explanations and adjuster summaries, cached on the claim."""

import logging

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.ai import templates
from app.ai.guardrails import is_grounded
from app.ai.provider import get_provider
from app.core.errors import ConflictError
from app.models import Claim, User
from app.schemas.explanation import ExplanationOut, SummaryOut
from app.services import claims

logger = logging.getLogger("app.explanation")

DECIDED_BY_ADJUSTER = ("APPROVED", "PARTIALLY_APPROVED", "REJECTED", "SETTLED")


def _cache(db: Session, claim: Claim, **values) -> None:
    """Write caches without bumping `version`: reading must not invalidate an adjuster's open claim."""
    db.execute(
        update(Claim)
        .where(Claim.id == claim.id)
        .values(updated_at=Claim.updated_at, **values)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def _require_decision(claim: Claim) -> None:
    if not claim.decision or claim.status in ("DRAFT", "SUBMITTED", "AI_PROCESSING"):
        raise ConflictError("This claim has not been assessed yet.", code="NOT_ASSESSED")


def _decision_data(claim: Claim) -> dict:
    """Only the decision (plus the final outcome if a person changed it): never documents or other people."""
    data = dict(claim.decision)
    if claim.status in DECIDED_BY_ADJUSTER:
        data["final_status"] = claim.status
        data["final_payable_paise"] = claim.payable_paise
    return data


def explain(db: Session, user: User, claim_id: int, lang: str) -> ExplanationOut:
    claim = claims.get_visible(db, user, claim_id)
    _require_decision(claim)
    cached = (claim.explanations or {}).get(lang)
    if cached:
        return ExplanationOut(lang=lang, **cached)

    decision = _decision_data(claim)
    changes = claim.counterfactuals or []
    provider = get_provider()
    text = provider.explain_decision(decision, changes, lang)
    source = "template" if type(provider).__name__ == "MockProvider" or provider.fallback_used else "ai"
    if not is_grounded(text, decision, changes):
        logger.warning("Explanation failed the guardrail", extra={"claim_id": claim.id})
        text, source = templates.explanation(decision, changes, lang), "template"
    entry = {"text": text, "source": source, "ai_fallback_used": provider.fallback_used}
    _cache(db, claim, explanations={**(claim.explanations or {}), lang: entry})
    return ExplanationOut(lang=lang, **entry)


def _summary_context(claim: Claim) -> dict:
    return {
        "type": claim.type,
        "cause": claim.cause,
        "status": claim.status,
        "description": claim.description,
        "claimed_paise": claim.claimed_paise,
        "engine_payable_paise": claim.decision["payable_paise"],
        "lines": claim.decision["lines"],
        "deductible_paise": claim.decision["deductible_paise"],
        "hard_rule_failures": [f["code"] for f in claim.decision["hard_rule_failures"]],
        "missing_documents": claim.decision["missing_documents"],
        "checks": [{"status": c["status"], "message": c["message"]} for c in claim.consistency or []],
        "risk_score": claim.risk_score or 0,
        "risk_level": claim.risk_level or "LOW",
        "risk_signals": claim.risk_breakdown or [],
    }


def summarize(db: Session, user: User, claim_id: int) -> SummaryOut:
    claim = claims.get_visible(db, user, claim_id)
    _require_decision(claim)
    if claim.ai_summary:
        return SummaryOut(summary=claim.ai_summary, ai_fallback_used=claim.ai_fallback_used)

    context = _summary_context(claim)
    provider = get_provider()
    text = provider.summarize_for_adjuster(context)
    if not is_grounded(text, context):
        logger.warning("Summary failed the guardrail", extra={"claim_id": claim.id})
        text = templates.summary(context)
    _cache(db, claim, ai_summary=text)
    return SummaryOut(summary=text, ai_fallback_used=claim.ai_fallback_used or provider.fallback_used)
