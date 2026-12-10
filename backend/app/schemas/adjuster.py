from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DocType
from app.schemas.estimate import MAX_PAISE


class _AdjusterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class DecisionRequest(_AdjusterRequest):
    decision: Literal["APPROVE", "PARTIAL", "REJECT"]
    approved_paise: int | None = Field(default=None, ge=0, le=MAX_PAISE)
    reason: str = Field(min_length=10, max_length=2000)
    version: int


class RequestInfoRequest(_AdjusterRequest):
    documents_needed: list[DocType] = Field(min_length=1, max_length=4)
    message: str = Field(min_length=10, max_length=2000)
    version: int


class SettleRequest(_AdjusterRequest):
    version: int | None = None
