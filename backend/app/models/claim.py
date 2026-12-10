from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.db.base import Base, UTCDateTime
from app.models.document import Document
from app.models.event import ClaimEvent
from app.models.policy import Policy
from app.models.user import User


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_number: Mapped[str] = mapped_column(String(40), unique=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policies.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(30))
    cause: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), index=True)
    incident_date: Mapped[date]
    intimation_date: Mapped[date | None]
    description: Mapped[str] = mapped_column(Text, default="")
    # What the customer typed, if anything. `claimed_paise` is derived from it or from the line items.
    declared_claimed_paise: Mapped[int | None] = mapped_column(BigInteger)
    claimed_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    payable_paise: Mapped[int | None] = mapped_column(BigInteger)

    decision: Mapped[dict | None] = mapped_column(JSON)
    counterfactuals: Mapped[list | None] = mapped_column(JSON)
    consistency: Mapped[list | None] = mapped_column(JSON)
    risk_score: Mapped[int | None] = mapped_column(index=True)
    risk_level: Mapped[str | None] = mapped_column(String(10))
    risk_breakdown: Mapped[list | None] = mapped_column(JSON)
    ai_recommendation: Mapped[dict | None] = mapped_column(JSON)
    ai_overridden: Mapped[bool] = mapped_column(default=False)
    ai_fallback_used: Mapped[bool] = mapped_column(default=False)
    ai_summary: Mapped[str | None] = mapped_column(Text)
    explanations: Mapped[dict | None] = mapped_column(JSON)
    requested_documents: Mapped[dict | None] = mapped_column(JSON)

    rules_version: Mapped[str | None] = mapped_column(String(20))
    assigned_adjuster_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    sla_due_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    version: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    policy: Mapped[Policy] = relationship()
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    assigned_adjuster: Mapped[User | None] = relationship(foreign_keys=[assigned_adjuster_id])
    line_items: Mapped[list["ClaimLineItem"]] = relationship(
        cascade="all, delete-orphan", order_by="ClaimLineItem.id"
    )
    documents: Mapped[list[Document]] = relationship(order_by=Document.id)
    # Append-only: no delete cascade on purpose.
    events: Mapped[list[ClaimEvent]] = relationship(order_by=ClaimEvent.id)

    # Optimistic locking: an UPDATE against a stale version raises StaleDataError.
    __mapper_args__ = {"version_id_col": version}


class ClaimLineItem(Base):
    __tablename__ = "claim_line_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    description: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(20))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(String(10), default="USER")
