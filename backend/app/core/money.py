"""Server-side formatting for generated sentences. Money stays integer paise everywhere else."""

from datetime import date


def format_inr(paise: int) -> str:
    """60_000_000 paise -> "₹6,00,000" (lakh grouping); paise shown only when present."""
    rupees, remainder = divmod(abs(paise), 100)
    digits = str(rupees)
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join([*groups, tail])
    if remainder:
        text += f".{remainder:02d}"
    return f"{'-' if paise < 0 else ''}₹{text}"


def format_date(value: date) -> str:
    return f"{value.day} {value:%b %Y}"
