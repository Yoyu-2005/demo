from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document


def get_by_id(db: Session, document_id: int) -> Document | None:
    return db.get(Document, document_id)


def exists_on_other_claim(db: Session, sha256: str, claim_id: int) -> bool:
    return (
        db.scalar(
            select(Document.id).where(Document.sha256 == sha256, Document.claim_id != claim_id).limit(1)
        )
        is not None
    )
