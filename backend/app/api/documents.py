from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import Document, DocumentStatus
from app.schemas.document import DocumentOut
from app.tasks.documents import process_document_task

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_CONTENT_TYPES = {"application/pdf", "text/plain"}

DbSession = Annotated[Session, Depends(get_db)]


@router.post("", response_model=DocumentOut, status_code=201)
def upload_document(file: UploadFile, db: DbSession) -> Document:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(415, "Solo se admiten PDF y texto plano")

    data = file.file.read(settings.max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "El fichero está vacío")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, "El fichero supera el tamaño máximo")

    document = Document(
        filename=file.filename or "sin-nombre",
        content_type=file.content_type,
        data=data,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    try:
        process_document_task.delay(document.id)
    except Exception as exc:
        document.status = DocumentStatus.FAILED
        document.error = "No se pudo encolar el procesamiento"
        db.commit()
        raise HTTPException(503, "Cola de procesamiento no disponible") from exc

    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(db: DbSession) -> list[Document]:
    return list(
        db.scalars(select(Document).order_by(Document.created_at.desc(), Document.id.desc()))
    )


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, db: DbSession) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Documento no encontrado")
    return document


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int, db: DbSession) -> None:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Documento no encontrado")
    db.delete(document)  # los trozos se borran en cascada
    db.commit()
