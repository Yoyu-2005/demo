from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_adjuster
from app.db.session import get_db
from app.models import User
from app.schemas.analytics import AnalyticsSummary
from app.services import analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
def analytics_summary(_: User = Depends(require_adjuster), db: Session = Depends(get_db)):
    return analytics.summary(db)
