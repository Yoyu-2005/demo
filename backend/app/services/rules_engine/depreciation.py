"""Depreciation rates and paise rounding. Pure functions."""

from calendar import monthrange
from datetime import date
from typing import Any


def add_months(start: date, months: int) -> date:
    year, month_index = divmod(start.month - 1 + months, 12)
    year += start.year
    month = month_index + 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


def metal_rate_percent(manufacture_date: date, incident_date: date, config: dict[str, Any]) -> int:
    for bracket in config["depreciation"]["METAL"]["age_brackets"]:
        limit = bracket["max_months"]
        if limit is None or incident_date <= add_months(manufacture_date, limit):
            return bracket["rate_percent"]
    raise ValueError("rules_config: METAL age brackets must end with max_months: null")


def rate_percent(category: str, manufacture_date: date, incident_date: date, config: dict[str, Any]) -> int:
    if category == "METAL":
        return metal_rate_percent(manufacture_date, incident_date, config)
    return config["depreciation"][category]["rate_percent"]


def deduction_paise(amount_paise: int, percent: int) -> int:
    """Round half up using integers only."""
    return (amount_paise * percent + 50) // 100
