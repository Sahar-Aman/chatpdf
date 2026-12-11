"""Evaluación de la recuperación del RAG sobre un corpus y unas preguntas fijas.

Mide si el fragmento correcto aparece entre los k primeros resultados, usando el mismo
troceado y el mismo modelo de embeddings que la aplicación. No necesita base de datos
ni clave de API: la similitud coseno se calcula en memoria (es la misma que usa pgvector).

    uv run python -m evals.rag_eval          # informe en pantalla
    uv run python -m evals.rag_eval --json   # informe en JSON
"""

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from app.core.config import settings
from app.services.chunking import chunk_text
from app.services.embeddings import Embedder, get_embedder

EVALS_DIR = Path(__file__).parent
KS = (1, 3, 5)


@dataclass(frozen=True)
class EvalChunk:
    document: str
    text: str


@dataclass(frozen=True)
class Question:
    question: str
    document: str | None  # None = la respuesta NO está en el corpus
    contains: str | None  # frase que debe contener el fragmento relevante


@dataclass(frozen=True)
class QuestionResult:
    question: str
    answerable: bool
    rank: int | None  # posición (1 = primero) del primer fragmento relevante; None si no aparece
    top_score: float
    top_document: str
    top_text: str


@dataclass(frozen=True)
class Report:
    n_answerable: int
    hit_at: dict[int, float]
    mrr: float
    answerable_top_score: float  # media de la mejor similitud en preguntas con respuesta
    unanswerable_top_score: float | None  # ídem en preguntas sin respuesta
    results: list[QuestionResult]


def load_corpus(directory: Path = EVALS_DIR / "corpus") -> list[EvalChunk]:
    chunks: list[EvalChunk] = []
    for path in sorted(directory.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        for piece in chunk_text(text, settings.chunk_size, settings.chunk_overlap):
            chunks.append(EvalChunk(path.name, piece))
    return chunks


def load_questions(path: Path = EVALS_DIR / "questions.json") -> list[Question]:
    return [Question(**item) for item in json.loads(path.read_text(encoding="utf-8"))]


def is_relevant(chunk: EvalChunk, question: Question) -> bool:
    assert question.document and question.contains
    return chunk.document == question.document and question.contains in chunk.text


def evaluate(
    embedder: Embedder,
    chunks: list[EvalChunk],
    questions: list[Question],
    max_k: int = max(KS),
) -> Report:
    matrix = np.array(embedder.embed_documents([c.text for c in chunks]), dtype=float)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)

    results: list[QuestionResult] = []
    for question in questions:
        query = np.array(embedder.embed_query(question.question), dtype=float)
        scores = matrix @ (query / np.linalg.norm(query))
        order = np.argsort(-scores)[:max_k]

        rank = None
        if question.document:
            rank = next(
                (pos for pos, idx in enumerate(order, 1) if is_relevant(chunks[idx], question)),
                None,
            )
        best = order[0]
        results.append(
            QuestionResult(
                question=question.question,
                answerable=question.document is not None,
                rank=rank,
                top_score=float(scores[best]),
                top_document=chunks[best].document,
                top_text=chunks[best].text,
            )
        )

    answerable = [r for r in results if r.answerable]
    unanswerable = [r for r in results if not r.answerable]
    return Report(
        n_answerable=len(answerable),
        hit_at={
            k: sum(1 for r in answerable if r.rank is not None and r.rank <= k) / len(answerable)
            for k in KS
        },
        mrr=sum(1 / r.rank for r in answerable if r.rank) / len(answerable),
        answerable_top_score=sum(r.top_score for r in answerable) / len(answerable),
        unanswerable_top_score=(max(r.top_score for r in unanswerable) if unanswerable else None),
        results=results,
    )


def format_report(report: Report) -> str:
    lines = [f"Preguntas con respuesta: {report.n_answerable}"]
    lines += [f"  hit@{k}: {value:.0%}" for k, value in report.hit_at.items()]
    lines.append(f"  MRR:   {report.mrr:.3f}")
    lines.append(
        f"Similitud media del mejor fragmento (con respuesta): {report.answerable_top_score:.2f}"
    )
    if report.unanswerable_top_score is not None:
        lines.append(
            f"Mayor similitud en preguntas SIN respuesta: {report.unanswerable_top_score:.2f}"
        )
    misses = [r for r in report.results if r.answerable and r.rank != 1]
    if misses:
        lines.append("\nPreguntas donde el fragmento correcto no fue el primero:")
        for r in misses:
            where = f"posición {r.rank}" if r.rank else "fuera del top"
            lines.append(
                f"  - {r.question} -> {where} (primero: {r.top_document}, {r.top_score:.2f})"
            )
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows no usa UTF-8 por defecto
    report = evaluate(get_embedder(), load_corpus(), load_questions())
    if "--json" in sys.argv:
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    else:
        print(format_report(report))


if __name__ == "__main__":
    main()
