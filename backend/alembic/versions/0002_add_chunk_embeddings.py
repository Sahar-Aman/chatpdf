"""add chunk embeddings

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Debe coincidir con EMBEDDING_DIM (app/services/embeddings.py).
EMBEDDING_DIM = 384


def upgrade() -> None:
    op.execute(f"ALTER TABLE chunks ADD COLUMN embedding vector({EMBEDDING_DIM})")
    # Índice aproximado (HNSW) para buscar por distancia coseno sin recorrer todos los trozos.
    op.execute(
        "CREATE INDEX ix_chunks_embedding ON chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_chunks_embedding")
    op.execute("ALTER TABLE chunks DROP COLUMN embedding")
