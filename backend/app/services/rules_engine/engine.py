"""The deterministic rules engine: same input + same rules version = same output.

`evaluate` performs no database or network access. Rules are read once from YAML and cached.
"""

from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.services.rules_engine.depreciation import deduction_paise, rate_percent

CONFIG_PATH = Path(__file__).with_name("rules_config.yaml")
ZERO_DEP = "ZERO_DEP"


@dataclass(frozen=True)
class PolicyInput:
    idv_paise: int
    manufacture_date: date
    start_date: date
    end_date: date
    deductible_paise: int | None = None
    addons: tuple[str, ...] = ()


@dataclass(frozen=True)
class LineInput:
    description: str
    category: str
    amount_paise: int


@dataclass(frozen=True)
class ClaimInput:
    type: str
    cause: str
    incident_date: date
    lines: tuple[LineInput, ...] = ()
    claimed_paise: int | None = None  # defaults to the line total (or IDV for theft)


@dataclass(frozen=True)
class LineResult:
    description: str
    category: str
    amount_paise: int
    dep_rate: float
    deduction_paise: int
    clause: str


@dataclass(frozen=True)
class RuleFailure:
    code: str
    message: str
    clause: str


@dataclass(frozen=True)
class Decision:
    outcome: str
    claimed_paise: int
    payable_paise: int
    deductible_paise: int
    rules_version: str
    lines: list[LineResult] = field(default_factory=list)
    hard_rule_failures: list[RuleFailure] = field(default_factory=list)
    missing_documents: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@lru_cache
def load_config() -> dict[str, Any]:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def required_documents(claim_type: str, claimed_paise: int, config: dict[str, Any]) -> list[str]:
    required = list(config["required_documents"][claim_type])
    if (
        claim_type in config["fir_threshold_claim_types"]
        and claimed_paise > config["fir_required_above_paise"]
        and "FIR" not in required
    ):
        required.append("FIR")
    return required


def _hard_rule_failures(
    policy: PolicyInput, claim: ClaimInput, today: date, config: dict[str, Any]
) -> list[RuleFailure]:
    codes = []
    if not policy.start_date <= claim.incident_date <= policy.end_date:
        codes.append("POLICY_INACTIVE")
    if claim.incident_date > today:
        codes.append("INCIDENT_IN_FUTURE")
    if claim.cause in config["excluded_causes"]:
        codes.append("EXCLUDED_CAUSE")
    rules = config["hard_rules"]
    return [RuleFailure(code, rules[code]["message"], rules[code]["clause"]) for code in codes]


def _assess_line(
    line: LineInput, policy: PolicyInput, incident_date: date, config: dict[str, Any]
) -> LineResult:
    if ZERO_DEP in policy.addons:
        percent, clause = 0, config["zero_dep_clause"]
    else:
        percent = rate_percent(line.category, policy.manufacture_date, incident_date, config)
        clause = config["depreciation"][line.category]["clause"]
    return LineResult(
        description=line.description,
        category=line.category,
        amount_paise=line.amount_paise,
        dep_rate=percent / 100,
        deduction_paise=deduction_paise(line.amount_paise, percent),
        clause=clause,
    )


def evaluate(
    policy: PolicyInput,
    claim_input: ClaimInput,
    documents_present: Iterable[str],
    today: date,
    config: dict[str, Any] | None = None,
) -> Decision:
    config = config or load_config()
    is_theft = claim_input.type == "THEFT"
    deductible = (
        config["deductible_default_paise"] if policy.deductible_paise is None else policy.deductible_paise
    )
    lines = (
        []
        if is_theft
        else [_assess_line(line, policy, claim_input.incident_date, config) for line in claim_input.lines]
    )

    claimed = claim_input.claimed_paise
    if claimed is None:
        claimed = policy.idv_paise if is_theft else sum(line.amount_paise for line in lines)

    present = set(documents_present)
    missing = [d for d in required_documents(claim_input.type, claimed, config) if d not in present]
    failures = _hard_rule_failures(policy, claim_input, today, config)

    if failures:
        payable = 0
    else:
        gross = policy.idv_paise if is_theft else sum(r.amount_paise - r.deduction_paise for r in lines)
        # Never above the IDV, never above what was claimed, never below zero.
        payable = max(0, min(policy.idv_paise, gross - deductible, claimed))

    if payable == 0:
        outcome = "REJECTED"
    elif payable == claimed:
        outcome = "APPROVED"
    else:
        outcome = "PARTIALLY_APPROVED"

    return Decision(
        outcome=outcome,
        claimed_paise=claimed,
        payable_paise=payable,
        deductible_paise=deductible,
        rules_version=config["version"],
        lines=lines,
        hard_rule_failures=failures,
        missing_documents=missing,
    )
