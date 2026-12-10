"""Domain enumerations. Stored as plain strings so SQLite and Postgres behave identically."""

from enum import StrEnum


class Role(StrEnum):
    CUSTOMER = "customer"
    ADJUSTER = "adjuster"


class ClaimType(StrEnum):
    ACCIDENT = "ACCIDENT"
    THEFT = "THEFT"
    NATURAL_CALAMITY = "NATURAL_CALAMITY"


class Cause(StrEnum):
    COLLISION = "COLLISION"
    SKID_OR_ROLLOVER = "SKID_OR_ROLLOVER"
    FALLING_OBJECT = "FALLING_OBJECT"
    VANDALISM = "VANDALISM"
    FIRE = "FIRE"
    FLOOD = "FLOOD"
    CYCLONE = "CYCLONE"
    EARTHQUAKE = "EARTHQUAKE"
    THEFT = "THEFT"
    DRUNK_DRIVING = "DRUNK_DRIVING"
    NO_VALID_LICENCE = "NO_VALID_LICENCE"
    COMMERCIAL_USE = "COMMERCIAL_USE"
    RACING = "RACING"


class ClaimStatus(StrEnum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    AI_PROCESSING = "AI_PROCESSING"
    AUTO_APPROVED = "AUTO_APPROVED"
    NEEDS_INFO = "NEEDS_INFO"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    PARTIALLY_APPROVED = "PARTIALLY_APPROVED"
    REJECTED = "REJECTED"
    SETTLED = "SETTLED"


class PartCategory(StrEnum):
    PLASTIC = "PLASTIC"
    RUBBER = "RUBBER"
    NYLON = "NYLON"
    FIBREGLASS = "FIBREGLASS"
    GLASS = "GLASS"
    METAL = "METAL"
    LABOUR = "LABOUR"


class LineSource(StrEnum):
    USER = "USER"
    AI = "AI"


class DocType(StrEnum):
    REPAIR_INVOICE = "REPAIR_INVOICE"
    DRIVING_LICENCE = "DRIVING_LICENCE"
    FIR = "FIR"
    RC = "RC"


class ExtractionStatus(StrEnum):
    PENDING = "PENDING"
    DONE = "DONE"
    FAILED = "FAILED"
