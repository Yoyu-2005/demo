from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_customer
from app.db.session import get_db
from app.models import User
from app.models.enums import DocType
from app.schemas.document import DocumentOut
from app.services import documents

router = APIRouter(tags=["documents"])


@router.post("/claims/{claim_id}/documents", response_model=DocumentOut, status_code=201)
def upload_document(
    claim_id: int,
    background: BackgroundTasks,
    doc_type: DocType = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(require_customer),
    db: Session = Depends(get_db),
):
    document = documents.upload(db, user, claim_id, doc_type.value, file)
    background.add_task(documents.extract_in_background, document.id)
    return document


@router.get("/documents/{document_id}/file", response_class=Response)
def document_file(document_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document, data = documents.get_file(db, user, document_id)
    return Response(
        content=data,
        media_type=document.mime_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(document.original_filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
