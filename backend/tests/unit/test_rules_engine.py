from datetime import date, timedelta

import pytest

from app.services.rules_engine.depreciation import add_months, deduction_paise, metal_rate_percent
from app.services.rules_engine.engine import (
    ClaimInput,
    LineInput,
    PolicyInput,
    evaluate,
    load_config,
    required_documents,
)

TODAY = date(2026, 6, 15)
INCIDENT = date(2026, 6, 10)
MANUFACTURED = date(2023, 10, 10)  # 2 years 8 months old at the incident
ALL_DOCS = ("REPAIR_INVOICE", "DRIVING_LICENCE", "FIR", "RC")

GOLDEN_LINES = (
    LineInput("Front bumper", "PLASTIC", 2_000_000),
    LineInput("Headlamp assembly", "GLASS", 1_500_000),
    LineInput("Bonnet", "METAL", 3_000_000),
    LineInput("Labour", "LABOUR", 2_000_000),
)


def policy(**overrides) -> PolicyInput:
    values = {
        "idv_paise": 60_000_000,
        "deductible_paise": 200_000,
        "addons": (),
        "manufacture_date": MANUFACTURED,
        "start_date": date(2026, 1, 1),
        "end_date": date(2026, 12, 31),
    }
    return PolicyInput(**(values | overrides))


def claim(**overrides) -> ClaimInput:
    values = {"type": "ACCIDENT", "cause": "COLLISION", "incident_date": INCIDENT, "lines": GOLDEN_LINES}
    return ClaimInput(**(values | overrides))


def run(p: PolicyInput | None = None, c: ClaimInput | None = None, docs=ALL_DOCS):
    return evaluate(p or policy(), c or claim(), docs, TODAY)


def test_golden_example():
    decision = run()

    assert decision.claimed_paise == 8_500_000
    assert decision.payable_paise == 6_850_000
    assert decision.outcome == "PARTIALLY_APPROVED"
    assert [line.deduction_paise for line in decision.lines] == [1_000_000, 0, 450_000, 0]
    assert [line.dep_rate for line in decision.lines] == [0.5, 0.0, 0.15, 0.0]
    assert all(line.clause for line in decision.lines)
    assert decision.deductible_paise == 200_000
    assert decision.rules_version == "2026.1"
    assert decision.hard_rule_failures == [] and decision.missing_documents == []


def test_golden_with_zero_depreciation():
    decision = run(policy(addons=("ZERO_DEP",)))

    assert decision.payable_paise == 8_300_000
    assert {line.deduction_paise for line in decision.lines} == {0}


def test_theft_pays_idv_less_deductible():
    decision = run(c=claim(type="THEFT", cause="THEFT", lines=()))

    assert decision.payable_paise == 59_800_000
    assert decision.claimed_paise == 60_000_000
    assert decision.lines == []


def test_same_input_same_output():
    assert run().to_dict() == run().to_dict()


@pytest.mark.parametrize(
    ("months", "rate_at_limit", "rate_after"),
    [(6, 0, 5), (12, 5, 10), (24, 10, 15), (36, 15, 25), (48, 25, 35), (60, 35, 40)],
)
def test_metal_age_bracket_boundaries(months, rate_at_limit, rate_after):
    made = date(2019, 1, 15)
    limit = add_months(made, months)

    assert metal_rate_percent(made, limit, load_config()) == rate_at_limit
    assert metal_rate_percent(made, limit + timedelta(days=1), load_config()) == rate_after


def test_brand_new_and_very_old_vehicles():
    made = date(2015, 5, 1)
    assert metal_rate_percent(made, made, load_config()) == 0
    assert metal_rate_percent(made, date(2026, 5, 1), load_config()) == 40


def test_add_months_clamps_to_month_end():
    assert add_months(date(2025, 8, 31), 6) == date(2026, 2, 28)


@pytest.mark.parametrize(
    ("category", "expected"),
    [("PLASTIC", 50), ("RUBBER", 50), ("NYLON", 50), ("FIBREGLASS", 30), ("GLASS", 0), ("LABOUR", 0)],
)
def test_flat_category_rates(category, expected):
    decision = run(c=claim(lines=(LineInput("part", category, 1_000_000),)))
    assert decision.lines[0].deduction_paise == 1_000_000 * expected // 100


@pytest.mark.parametrize("incident", [date(2025, 12, 31), date(2027, 1, 1)])
def test_policy_inactive_rejects(incident):
    decision = evaluate(policy(), claim(incident_date=incident), ALL_DOCS, date(2027, 6, 1))

    assert decision.outcome == "REJECTED"
    assert decision.payable_paise == 0
    assert [f.code for f in decision.hard_rule_failures] == ["POLICY_INACTIVE"]
    assert decision.hard_rule_failures[0].clause


@pytest.mark.parametrize("incident", [date(2026, 1, 1), date(2026, 12, 31)])
def test_policy_period_is_inclusive(incident):
    decision = evaluate(policy(), claim(incident_date=incident), ALL_DOCS, date(2026, 12, 31))
    assert decision.hard_rule_failures == []


@pytest.mark.parametrize("cause", ["DRUNK_DRIVING", "NO_VALID_LICENCE", "COMMERCIAL_USE", "RACING"])
def test_excluded_causes_reject(cause):
    decision = run(c=claim(cause=cause))

    assert decision.outcome == "REJECTED"
    assert [f.code for f in decision.hard_rule_failures] == ["EXCLUDED_CAUSE"]


def test_incident_in_future_rejects():
    decision = run(c=claim(incident_date=TODAY + timedelta(days=1)))
    assert [f.code for f in decision.hard_rule_failures] == ["INCIDENT_IN_FUTURE"]


def test_payout_floor_is_zero():
    decision = run(c=claim(lines=(LineInput("clip", "METAL", 100_000),)))

    assert decision.payable_paise == 0
    assert decision.outcome == "REJECTED"


def test_payout_is_capped_at_idv():
    decision = run(c=claim(lines=(LineInput("everything", "LABOUR", 90_000_000),)))
    assert decision.payable_paise == 60_000_000


def test_payout_never_exceeds_declared_claim():
    decision = run(c=claim(claimed_paise=5_000_000))

    assert decision.payable_paise == 5_000_000
    assert decision.outcome == "APPROVED"


def test_zero_deductible_full_approval_and_default_deductible():
    lines = (LineInput("labour", "LABOUR", 1_000_000),)
    assert run(policy(deductible_paise=0), claim(lines=lines)).outcome == "APPROVED"
    assert run(policy(deductible_paise=None), claim(lines=lines)).deductible_paise == 200_000


@pytest.mark.parametrize(
    ("amount", "percent", "expected"), [(1, 50, 1), (3, 50, 2), (101, 5, 5), (110, 5, 6), (333, 15, 50)]
)
def test_rounding_is_half_up(amount, percent, expected):
    assert deduction_paise(amount, percent) == expected


def test_rounding_happens_per_line():
    lines = (LineInput("a", "PLASTIC", 1_000_001), LineInput("b", "PLASTIC", 1_000_001))
    decision = run(c=claim(lines=lines))
    assert [line.deduction_paise for line in decision.lines] == [500_001, 500_001]


def test_required_documents():
    config = load_config()
    assert required_documents("ACCIDENT", 10_000_000, config) == ["REPAIR_INVOICE", "DRIVING_LICENCE"]
    assert "FIR" in required_documents("ACCIDENT", 10_000_001, config)
    assert "FIR" in required_documents("NATURAL_CALAMITY", 10_000_001, config)
    assert required_documents("THEFT", 1, config) == ["FIR", "RC", "DRIVING_LICENCE"]


def test_missing_documents_are_listed():
    assert run(docs=("REPAIR_INVOICE",)).missing_documents == ["DRIVING_LICENCE"]
