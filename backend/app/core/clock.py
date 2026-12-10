from datetime import UTC, date, datetime, timedelta, timezone

# Business dates (incident, policy period) follow India Standard Time; timestamps are stored in UTC.
IST = timezone(timedelta(hours=5, minutes=30))


def utcnow() -> datetime:
    return datetime.now(UTC)


def today() -> date:
    return datetime.now(IST).date()
