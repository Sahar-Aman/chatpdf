from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentStatus
from app.services.chunking import chunk_text
from app.services.extraction import extract_text


def process_document(db: Session, document_id: int) -> None:
    """Extrae el texto del documento, lo trocea y guarda los trozos.

    Es idempotente: si se vuelve a ejecutar, sustituye los trozos anteriores.
    Cualquier error deja el documento en estado `failed` con el motivo.
    """
    document = db.get(Document, document_id)
    if document is None:
        return

    document.status = DocumentStatus.PROCESSING
    document.error = None
    db.commit()

    try:
        text = extract_text(document.data, document.content_type)
        pieces = chunk_text(text)
        # Borrar los trozos antiguos ANTES de insertar los nuevos: si no, SQLAlchemy
        # inserta primero y choca con la restricción única (document_id, position).
        document.chunks.clear()
        db.flush()
        document.chunks = [Chunk(position=i, text=piece) for i, piece in enumerate(pieces)]
        document.status = DocumentStatus.DONE
    except Exception as exc:  # noqa: BLE001 - cualquier fallo debe dejar el documento en `failed`
        db.rollback()
        document = db.get(Document, document_id)
        document.status = DocumentStatus.FAILED
        document.error = f"{type(exc).__name__}: {exc}"[:500]
    db.commit()
