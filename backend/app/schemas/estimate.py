from datetime import date

from pydantic import BaseModel, Field

from app.models.enums import Cause, ClaimType, PartCategory

MAX_PAISE = 10_000_000_000  # ₹10 crore: far above any private-car claim


class LineItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    category: PartCategory
    amount_paise: int = Field(gt=0, le=MAX_PAISE)


class EstimateRequest(BaseModel):
    policy_id: int
    type: ClaimType
    cause: Cause
    incident_date: date
    line_items: list[LineItemIn] = Field(default_factory=list, max_length=50)
    claimed_paise: int | None = Field(default=None, gt=0, le=MAX_PAISE)


class Counterfactual(BaseModel):
    change: str
    new_outcome: str
    new_payable_paise: int
    delta_paise: int
    message: str


class DecisionLine(BaseModel):
    description: str
    category: str
    amount_paise: int
    dep_rate: float
    deduction_paise: int
    clause: str


class RuleFailureOut(BaseModel):
    code: str
    message: str
    clause: str


class DecisionOut(BaseModel):
    outcome: str
    claimed_paise: int
    payable_paise: int
    deductible_paise: int
    rules_version: str
    lines: list[DecisionLine]
    hard_rule_failures: list[RuleFailureOut]
    missing_documents: list[str]


class EstimateResponse(BaseModel):
    decision: DecisionOut
    counterfactuals: list[Counterfactual]
