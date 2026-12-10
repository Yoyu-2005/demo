from dataclasses import replace
from datetime import date, timedelta

import pytest

from app.services import consistency, risk, routing
from app.services.consistency import DocumentFields

BASE = risk.RiskContext(
    policy_start=date(2026, 1, 1),
    incident_date=date(2026, 5, 1),
    intimation_date=date(2026, 5, 2),
    claimed_paise=1_000_000,
    idv_paise=60_000_000,
)


def failed(*codes):
    return [{"check": code, "status": "FAIL"} for code in codes]


@pytest.mark.parametrize(
    ("changes", "signal", "points"),
    [
        ({"incident_date": date(2026, 1, 31), "intimation_date": date(2026, 1, 31)}, "NEW_POLICY", 30),
        ({"duplicate_document": True}, "DUPLICATE_DOCUMENT", 40),
        ({"claimed_paise": 48_000_001}, "HIGH_VALUE", 15),
        ({"other_claims_last_year": 2}, "FREQUENT_CLAIMS", 20),
        ({"intimation_date": date(2026, 5, 9)}, "LATE_INTIMATION", 15),
        ({"checks": failed("VEHICLE_REG", "VEHICLE_REG")}, "VEHICLE_MISMATCH", 25),
        ({"checks": failed("INVOICE_DATE")}, "INVOICE_BEFORE_INCIDENT", 25),
        ({"checks": failed("NAME", "NAME")}, "NAME_MISMATCH", 10),
        ({"checks": failed("AMOUNT")}, "AMOUNT_MISMATCH", 15),
        ({"confidences": (0.9, 0.69)}, "LOW_CONFIDENCE", 10),
    ],
)
def test_each_risk_signal(changes, signal, points):
    score, _, breakdown = risk.assess(replace(BASE, **changes))

    assert score == points
    assert [(b["signal"], b["points"]) for b in breakdown] == [(signal, points)]


def test_risk_boundaries_do_not_trigger():
    context = replace(
        BASE,
        policy_start=date(2026, 3, 31),  # incident is day 31
        intimation_date=BASE.incident_date + timedelta(days=7),
        claimed_paise=48_000_000,
        other_claims_last_year=1,
        confidences=(0.7,),
        checks=[{"check": "VEHICLE_REG", "status": "WARN"}],
    )
    assert risk.assess(context) == (0, "LOW", [])


def test_risk_is_capped():
    score, level, _ = risk.assess(
        replace(BASE, duplicate_document=True, other_claims_last_year=5, claimed_paise=59_000_000,
                checks=failed("VEHICLE_REG", "INVOICE_DATE", "NAME", "AMOUNT"))
    )  # fmt: skip
    assert (score, level) == (100, "HIGH")


@pytest.mark.parametrize(("score", "level"), [(0, "LOW"), (19, "LOW"), (20, "MEDIUM"), (49, "MEDIUM"), (50, "HIGH")])
def test_risk_levels(score, level):
    assert risk.level_for(score) == level


def checks_for(doc_type, fields, incident=date(2026, 5, 1), claimed=8_500_000):
    results = consistency.run_checks(
        "KA01AB1234", "Priya Sharma", incident, claimed, [DocumentFields(1, doc_type, fields)]
    )
    return {c["check"]: c for c in results}


INVOICE = {
    "vehicle_reg": "ka 01-ab 1234",
    "customer_name": "Sharma Priya",
    "invoice_date": "2026-05-01",
    "total_paise": 8_925_000,  # exactly 5% above
}


def test_clean_invoice_passes_with_normalisation_and_tolerance():
    results = checks_for("REPAIR_INVOICE", INVOICE)

    assert set(results) == {"VEHICLE_REG", "NAME", "INVOICE_DATE", "AMOUNT"}
    assert {c["status"] for c in results.values()} == {"PASS"}


def test_invoice_mismatches_fail_and_name_both_values():
    results = checks_for(
        "REPAIR_INVOICE",
        {"vehicle_reg": "KA01AB1284", "customer_name": "Rakesh Gupta",
         "invoice_date": "2026-04-30", "total_paise": 8_925_100},
    )  # fmt: skip

    assert {c["status"] for c in results.values()} == {"FAIL"}
    vehicle = results["VEHICLE_REG"]
    assert (vehicle["value_a"], vehicle["value_b"], vehicle["field"]) == ("KA01AB1234", "KA01AB1284", "vehicle_reg")


def test_unreadable_values_warn():
    for doc_type in ("REPAIR_INVOICE", "DRIVING_LICENCE", "FIR", "RC"):
        fields = dict.fromkeys(
            ["vehicle_reg", "customer_name", "invoice_date", "total_paise", "date", "valid_until"], None
        )
        if doc_type == "DRIVING_LICENCE":
            del fields["vehicle_reg"]
        assert {c["status"] for c in checks_for(doc_type, fields).values()} == {"WARN"}


@pytest.mark.parametrize(
    ("fir_date", "status"),
    [("2026-04-30", "FAIL"), ("2026-05-01", "PASS"), ("2026-05-04", "PASS"), ("2026-05-05", "WARN")],
)
def test_fir_date_window(fir_date, status):
    assert checks_for("FIR", {"date": fir_date})["FIR_DATE"]["status"] == status


@pytest.mark.parametrize(("valid_until", "status"), [("2026-05-01", "PASS"), ("2026-04-30", "FAIL")])
def test_licence_validity(valid_until, status):
    result = checks_for("DRIVING_LICENCE", {"holder_name": "PRIYA SHARMA", "valid_until": valid_until})
    assert result["LICENCE_VALIDITY"]["status"] == status
    assert result["NAME"]["status"] == "PASS"


def route(**overrides):
    values = {
        "claim_type": "ACCIDENT",
        "payable_paise": 5_000_000,
        "hard_failures": False,
        "missing_documents": [],
        "checks": [{"check": "NAME", "status": "PASS"}],
        "risk_score": 19,
    }
    return routing.route(**(values | overrides))


def test_auto_approval_at_the_limits():
    assert route() == "AUTO_APPROVED"


@pytest.mark.parametrize(
    "changes",
    [
        {"payable_paise": 5_000_001},
        {"payable_paise": 0},
        {"risk_score": 20},
        {"claim_type": "THEFT"},
        {"hard_failures": True},
        {"checks": [{"check": "NAME", "status": "WARN"}]},
        {"needs_human": True},
    ],
)
def test_anything_else_goes_to_a_person(changes):
    assert route(**changes) == "UNDER_REVIEW"


def test_missing_documents_need_info():
    assert route(missing_documents=["FIR"]) == "NEEDS_INFO"


@pytest.mark.parametrize(
    ("outcome", "expected"), [("APPROVED", "APPROVE"), ("PARTIALLY_APPROVED", "PARTIAL"), ("REJECTED", "REJECT")]
)
def test_recommendation(outcome, expected):
    decision = {"outcome": outcome, "hard_rule_failures": []}
    checks = [{"check": "LICENCE_VALIDITY", "status": "FAIL"}]
    result = routing.recommend(decision, "HIGH", checks)

    assert result["recommendation"] == expected
    assert "licence" in result["reason"] and "HIGH" in result["reason"]
