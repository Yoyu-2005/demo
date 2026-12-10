"""Role-specific claim views. The customer schemas must never gain risk, consistency or AI fields."""

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import Cause, ClaimType
from app.schemas.common import ORMModel
from app.schemas.document import DocumentOut
from app.schemas.estimate import MAX_PAISE, Counterfactual, DecisionOut, LineItemIn
from app.schemas.policy import PolicyOut


class ClaimCreate(BaseModel):
    policy_id: int
    type: ClaimType
    cause: Cause
    incident_date: date
    description: str = Field(default="", max_length=2000)
    line_items: list[LineItemIn] = Field(default_factory=list, max_length=50)
    claimed_paise: int | None = Field(default=None, gt=0, le=MAX_PAISE)


class ClaimUpdate(BaseModel):
    type: ClaimType | None = None
    cause: Cause | None = None
    incident_date: date | None = None
    description: str | None = Field(default=None, max_length=2000)
    line_items: list[LineItemIn] | None = Field(default=None, max_length=50)
    claimed_paise: int | None = Field(default=None, gt=0, le=MAX_PAISE)


class LineItemOut(ORMModel):
    id: int
    description: str
    category: str
    amount_paise: int
    source: str


class EventOut(ORMModel):
    id: int
    from_status: str | None
    to_status: str
    actor_role: str
    note: str
    created_at: datetime


class RequestedDocuments(BaseModel):
    types: list[str]
    message: str


class ClaimListItem(BaseModel):
    id: int
    claim_number: str
    type: str
    status: str
    incident_date: date
    claimed_paise: int
    payable_paise: int | None
    vehicle_reg: str
    make_model: str
    sla_due_at: datetime | None
    created_at: datetime


class AdjusterClaimListItem(ClaimListItem):
    customer_name: str
    risk_score: int | None
    risk_level: str | None
    assigned_adjuster_name: str | None


class ClaimCustomerView(BaseModel):
    id: int
    claim_number: str
    policy: PolicyOut
    type: str
    cause: str
    status: str
    incident_date: date
    intimation_date: date | None
    description: str
    claimed_paise: int
    payable_paise: int | None
    decision: DecisionOut | None
    counterfactuals: list[Counterfactual]
    line_items: list[LineItemOut]
    documents: list[DocumentOut]
    verification_notes: list[str]
    requested_documents: RequestedDocuments | None
    decision_reason: str | None
    ai_fallback_used: bool
    rules_version: str | None
    sla_due_at: datetime | None
    version: int
    created_at: datetime
    updated_at: datetime


class CustomerInfo(ORMModel):
    id: int
    name: str
    email: str


class ConsistencyCheck(BaseModel):
    check: str
    status: str
    field: str
    source_a: str
    value_a: str | None
    source_b: str
    value_b: str | None
    message: str
    document_id: int | None = None


class RiskSignal(BaseModel):
    signal: str
    points: int
    detail: str


class Recommendation(BaseModel):
    recommendation: str
    reason: str


class ClaimAdjusterView(ClaimCustomerView):
    customer: CustomerInfo
    consistency: list[ConsistencyCheck]
    risk_score: int | None
    risk_level: str | None
    risk_breakdown: list[RiskSignal]
    ai_recommendation: Recommendation | None
    ai_overridden: bool
    assigned_adjuster_id: int | None
