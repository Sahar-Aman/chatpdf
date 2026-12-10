from app.db.session import SessionLocal
from app.services.embeddings import get_embedder
from app.services.processing import process_document
from app.tasks.celery_app import celery_app


@celery_app.task(name="documents.process")
def process_document_task(document_id: int) -> None:
    with SessionLocal() as db:
        process_document(db, document_id, get_embedder())
