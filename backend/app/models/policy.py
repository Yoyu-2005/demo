from datetime import date

from sqlalchemy import JSON, BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(primary_key=True)
    policy_number: Mapped[str] = mapped_column(String(40), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    vehicle_reg: Mapped[str] = mapped_column(String(20))
    make_model: Mapped[str] = mapped_column(String(80))
    manufacture_date: Mapped[date]
    idv_paise: Mapped[int] = mapped_column(BigInteger)
    deductible_paise: Mapped[int] = mapped_column(BigInteger, default=200_000)
    addons: Mapped[list[str]] = mapped_column(JSON, default=list)
    start_date: Mapped[date]
    end_date: Mapped[date]

    user: Mapped[User] = relationship()
