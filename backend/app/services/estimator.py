"""Pre-claim coverage estimator: a dry run of the rules engine. Nothing is persisted."""

from sqlalchemy.orm import Session

from app.core import clock
from app.models import Policy, User
from app.schemas.estimate import EstimateRequest, EstimateResponse
from app.services import counterfactuals, policies
from app.services.rules_engine.engine import ClaimInput, LineInput, PolicyInput, evaluate


def policy_input(policy: Policy) -> PolicyInput:
    return PolicyInput(
        idv_paise=policy.idv_paise,
        deductible_paise=policy.deductible_paise,
        addons=tuple(policy.addons or ()),
        manufacture_date=policy.manufacture_date,
        start_date=policy.start_date,
        end_date=policy.end_date,
    )


def estimate(db: Session, user: User, request: EstimateRequest) -> EstimateResponse:
    policy = policies.get_owned(db, user, request.policy_id)
    claim = ClaimInput(
        type=request.type.value,
        cause=request.cause.value,
        incident_date=request.incident_date,
        lines=tuple(LineInput(item.description, item.category.value, item.amount_paise) for item in request.line_items),
        claimed_paise=request.claimed_paise,
    )
    inputs, today = policy_input(policy), clock.today()
    decision = evaluate(inputs, claim, documents_present=(), today=today)
    changes = counterfactuals.generate(inputs, claim, set(), today, decision)
    return EstimateResponse(decision=decision.to_dict(), counterfactuals=changes)
