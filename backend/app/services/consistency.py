"""Cross-document consistency checks (AGENTS.md §7). Pure functions."""

from dataclasses import asdict, dataclass
from datetime import date

from rapidfuzz import fuzz, utils

from app.core.money import format_date, format_inr

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"
NAME_THRESHOLD = 85
AMOUNT_TOLERANCE_PERCENT = 5
FIR_WINDOW_DAYS = 3

NAME_FIELDS = {"REPAIR_INVOICE": "customer_name", "DRIVING_LICENCE": "holder_name", "RC": "owner_name",
               "FIR": "complainant_name"}  # fmt: skip
LABELS = {
    "REPAIR_INVOICE": "Repair invoice",
    "DRIVING_LICENCE": "Driving licence",
    "FIR": "FIR",
    "RC": "Registration certificate",
}


@dataclass(frozen=True)
class DocumentFields:
    document_id: int
    doc_type: str
    fields: dict


@dataclass(frozen=True)
class Check:
    check: str
    status: str
    field: str
    source_a: str
    value_a: str | None
    source_b: str  # always the document type
    value_b: str | None
    message: str
    document_id: int | None = None


def normalise_reg(value: str) -> str:
    return value.upper().replace(" ", "").replace("-", "")


def name_score(a: str, b: str) -> float:
    return fuzz.token_sort_ratio(a, b, processor=utils.default_process)


def _parse_date(value) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def _check(code, status, field, source_a, value_a, doc: DocumentFields, value_b, message) -> Check:
    return Check(code, status, field, source_a, value_a, doc.doc_type, value_b, message, doc.document_id)


def _vehicle(doc: DocumentFields, policy_reg: str) -> Check:
    label, found = LABELS[doc.doc_type], doc.fields.get("vehicle_reg")
    if not found:
        status, message = WARN, f"{label}: vehicle number could not be read."
    elif normalise_reg(found) == normalise_reg(policy_reg):
        status, message = PASS, f"{label}: vehicle number matches the policy."
    else:
        status, message = FAIL, f"{label} shows {found}, but the policy covers {policy_reg}."
    return _check("VEHICLE_REG", status, "vehicle_reg", "Policy", policy_reg, doc, found, message)


def _name(doc: DocumentFields, holder: str) -> Check:
    field = NAME_FIELDS[doc.doc_type]
    label, found = LABELS[doc.doc_type], doc.fields.get(field)
    if not found:
        status, message = WARN, f"{label}: name could not be read."
    elif name_score(holder, found) >= NAME_THRESHOLD:
        status, message = PASS, f"{label}: name matches the policyholder."
    else:
        status, message = FAIL, f"{label} names {found}, but the policyholder is {holder}."
    return _check("NAME", status, field, "Policy", holder, doc, found, message)


def _invoice_date(doc: DocumentFields, incident: date) -> Check:
    found = _parse_date(doc.fields.get("invoice_date"))
    if found is None:
        status, message = WARN, "Invoice date could not be read."
    elif found >= incident:
        status, message = PASS, "Invoice is dated on or after the incident."
    else:
        status, message = FAIL, "Invoice is dated before the incident."
    return _check(
        "INVOICE_DATE", status, "invoice_date", "Claim", format_date(incident), doc,
        format_date(found) if found else None, message,
    )  # fmt: skip


def _fir_date(doc: DocumentFields, incident: date) -> Check:
    found = _parse_date(doc.fields.get("date"))
    if found is None:
        status, message = WARN, "FIR date could not be read."
    elif found < incident:
        status, message = FAIL, "FIR is dated before the incident."
    elif (found - incident).days <= FIR_WINDOW_DAYS:
        status, message = PASS, "FIR was filed within 3 days of the incident."
    else:
        status, message = WARN, f"FIR was filed {(found - incident).days} days after the incident."
    return _check(
        "FIR_DATE", status, "date", "Claim", format_date(incident), doc,
        format_date(found) if found else None, message,
    )  # fmt: skip


def _amount(doc: DocumentFields, claimed: int) -> Check:
    total = doc.fields.get("total_paise")
    if total is None:
        status, message = WARN, "Invoice total could not be read."
    elif abs(total - claimed) * 100 <= AMOUNT_TOLERANCE_PERCENT * claimed:
        status, message = PASS, "Invoice total agrees with the claimed amount."
    else:
        status = FAIL
        message = f"Invoice total {format_inr(total)} differs from the claimed {format_inr(claimed)}."
    return _check(
        "AMOUNT", status, "total_paise", "Claim", format_inr(claimed), doc,
        None if total is None else format_inr(total), message,
    )  # fmt: skip


def _licence(doc: DocumentFields, incident: date) -> Check:
    found = _parse_date(doc.fields.get("valid_until"))
    if found is None:
        status, message = WARN, "Licence validity could not be read."
    elif found >= incident:
        status, message = PASS, "Licence was valid on the incident date."
    else:
        status, message = FAIL, "Licence had expired before the incident (possible NO_VALID_LICENCE)."
    return _check(
        "LICENCE_VALIDITY", status, "valid_until", "Claim", format_date(incident), doc,
        format_date(found) if found else None, message,
    )  # fmt: skip


def run_checks(
    policy_reg: str,
    holder_name: str,
    incident_date: date,
    claimed_paise: int,
    documents: list[DocumentFields],
) -> list[dict]:
    checks: list[Check] = []
    for doc in documents:
        if "vehicle_reg" in doc.fields:
            checks.append(_vehicle(doc, policy_reg))
        # A police complainant is often not the policyholder, so FIR names are not compared (§7).
        if doc.doc_type in ("REPAIR_INVOICE", "DRIVING_LICENCE", "RC"):
            checks.append(_name(doc, holder_name))
        if doc.doc_type == "REPAIR_INVOICE":
            checks.append(_invoice_date(doc, incident_date))
            checks.append(_amount(doc, claimed_paise))
        elif doc.doc_type == "FIR":
            checks.append(_fir_date(doc, incident_date))
        elif doc.doc_type == "DRIVING_LICENCE":
            checks.append(_licence(doc, incident_date))
    return [asdict(check) for check in checks]
