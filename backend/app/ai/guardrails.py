"""Reject generated text that mentions money the rules engine never produced."""

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Any

_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_CURRENCY_BEFORE = re.compile(rf"(?:₹|\brs\.?|\binr|रु\.?|ರೂ\.?)\s*({_NUMBER})", re.IGNORECASE)
_CURRENCY_AFTER = re.compile(rf"({_NUMBER})\s*(?:/-|rupees?|रुपये|रुपए|ರೂಪಾಯಿ)", re.IGNORECASE)
_GROUPED = re.compile(r"(?<![\d,])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?)(?![\d,])")
_BARE = re.compile(r"(?<![\w,.\-/])(\d{4,})(?![\w\-/]|[,.]\d)")
# Amounts written in words cannot be verified, so they are never allowed.
_MAGNITUDE = re.compile(
    r"\d\s*(?:lakhs?|lacs?|crores?|thousand|million|k\b|लाख|करोड़|हज़ार|हजार|ಲಕ್ಷ|ಕೋಟಿ|ಸಾವಿರ)",
    re.IGNORECASE,
)


def _to_ascii_digits(text: str) -> str:
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in unicodedata.normalize("NFC", text))


def _paise(number: str) -> int | None:
    try:
        return int(Decimal(number.replace(",", "").rstrip(".")) * 100)
    except (InvalidOperation, ValueError):
        return None


def amounts_in_text(text: str) -> list[int | None]:
    text = _to_ascii_digits(text)
    found = [
        match.group(1) for pattern in (_CURRENCY_BEFORE, _CURRENCY_AFTER, _GROUPED) for match in pattern.finditer(text)
    ]
    # Unmarked long numbers count too, except calendar years.
    found += [m.group(1) for m in _BARE.finditer(text) if not 1900 <= int(m.group(1)) <= 2100]
    return [_paise(number) for number in found]


def allowed_amounts(*payloads: Any) -> set[int]:
    """Every *_paise value in the data, amounts quoted in its messages, and obvious differences."""
    allowed: set[int] = {0}

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key.endswith("_paise") and isinstance(item, int):
                    allowed.add(abs(item))
                else:
                    walk(item)
            claimed, payable = value.get("claimed_paise"), value.get("payable_paise")
            if isinstance(claimed, int) and isinstance(payable, int):
                allowed.add(abs(claimed - payable))
            lines = value.get("lines")
            if isinstance(lines, list):
                allowed.add(sum(line.get("deduction_paise", 0) for line in lines))
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str):
            allowed.update(a for a in amounts_in_text(value) if a is not None)

    for payload in payloads:
        walk(payload)
    return allowed


def is_grounded(text: str, *payloads: Any) -> bool:
    if not text.strip() or _MAGNITUDE.search(_to_ascii_digits(text)):
        return False
    allowed = allowed_amounts(*payloads)
    return all(amount in allowed for amount in amounts_in_text(text))
