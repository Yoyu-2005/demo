"""Upload, extraction and authorised download of claim documents."""

import hashlib
import logging
from pathlib import PurePosixPath, PureWindowsPath

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.ai.provider import get_provider, unreadable
from app.core.config import get_settings
from app.core.errors import NotFoundError, PayloadTooLargeError, UnprocessableError, UnsupportedMediaError
from app.db.session import SessionLocal
from app.models import Document, User
from app.models.enums import ExtractionStatus, Role
from app.repositories import documents as document_repo
from app.services import claims
from app.storage.local import get_storage

logger = logging.getLogger("app.documents")

MAX_DOCUMENTS_PER_CLAIM = 20
# mime type -> (extension, magic bytes). The declared type must match the content.
ALLOWED = {
    "application/pdf": ("pdf", b"%PDF-"),
    "image/jpeg": ("jpg", b"\xff\xd8\xff"),
    "image/png": ("png", b"\x89PNG\r\n\x1a\n"),
}


def _clean_filename(name: str | None) -> str:
    base = PurePosixPath(PureWindowsPath(name or "").name).name
    return "".join(c for c in base if c.isprintable() and c != '"')[-200:] or "document"


def upload(db: Session, user: User, claim_id: int, doc_type: str, file: UploadFile) -> Document:
    claim = claims.get_editable(db, user, claim_id)
    if len(claim.documents) >= MAX_DOCUMENTS_PER_CLAIM:
        raise UnprocessableError("This claim already has the maximum number of documents.")

    mime_type = (file.content_type or "").lower()
    if mime_type not in ALLOWED:
        raise UnsupportedMediaError()
    limit_mb = get_settings().max_upload_mb
    data = file.file.read(limit_mb * 1024 * 1024 + 1)
    if len(data) > limit_mb * 1024 * 1024:
        raise PayloadTooLargeError(f"Files must be {limit_mb} MB or smaller.")
    extension, magic = ALLOWED[mime_type]
    if not data.startswith(magic):
        raise UnsupportedMediaError("The file content does not match its type.")

    document = Document(
        claim_id=claim.id,
        doc_type=doc_type,
        original_filename=_clean_filename(file.filename),
        storage_key=get_storage().save(data, extension),
        mime_type=mime_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        extraction_status=ExtractionStatus.PENDING.value,
    )
    db.add(document)
    db.commit()
    return document


def extract(db: Session, document: Document) -> None:
    """Run AI extraction for one document. Never raises; failure is recorded on the document."""
    try:
        data = get_storage().load(document.storage_key)
        result = get_provider().extract_document(data, document.mime_type, document.doc_type)
        status = ExtractionStatus.DONE
    except Exception:
        logger.exception("Extraction failed", extra={"document_id": document.id, "claim_id": document.claim_id})
        result = unreadable(document.doc_type)
        status = ExtractionStatus.FAILED
    document.extracted = {"fields": result.fields, "confidence": result.confidence}
    document.min_confidence = result.min_confidence
    document.ai_fallback_used = result.fallback_used
    document.extraction_status = status.value
    db.commit()


def extract_in_background(document_id: int) -> None:
    with SessionLocal() as db:
        document = document_repo.get_by_id(db, document_id)
        if document is not None and document.extraction_status == ExtractionStatus.PENDING:
            extract(db, document)


def get_file(db: Session, user: User, document_id: int) -> tuple[Document, bytes]:
    document = document_repo.get_by_id(db, document_id)
    if document is not None:
        claim = claims.claim_repo.get_by_id(db, document.claim_id)
        if user.role == Role.ADJUSTER or claim.user_id == user.id:
            try:
                return document, get_storage().load(document.storage_key)
            except FileNotFoundError:
                logger.error("Stored file is missing", extra={"document_id": document.id})
    raise NotFoundError("We could not find that document.", code="DOCUMENT_NOT_FOUND")
