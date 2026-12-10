from celery import Celery

from app.core.config import settings

celery_app = Celery("chatpdf", broker=settings.redis_url, include=["app.tasks.documents"])
# La tarea se confirma al terminar: si el worker muere a mitad, se reencola.
celery_app.conf.task_acks_late = True
