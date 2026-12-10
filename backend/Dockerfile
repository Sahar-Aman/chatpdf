FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv

WORKDIR /app

# Dependencias primero: esta capa solo se reconstruye si cambian pyproject/uv.lock
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed

# El modelo de embeddings se descarga al construir la imagen, no al arrancar cada contenedor.
# Está antes del código para que cambiar el código no vuelva a descargarlo.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')"

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

# Aplica las migraciones y arranca la API. Railway inyecta PORT; en local usamos 8000.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
