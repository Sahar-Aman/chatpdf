import pytest

from evals.rag_eval import (
    EvalChunk,
    Question,
    evaluate,
    format_report,
    is_relevant,
    load_corpus,
    load_questions,
)
from tests.fakes import FakeEmbedder

CHUNKS = [
    EvalChunk("a.txt", "la biblioteca abre a las nueve"),
    EvalChunk("a.txt", "el comedor cierra a las tres"),
    EvalChunk("b.txt", "la garantía dura tres años"),
]


def test_rank_is_the_position_of_the_first_relevant_chunk():
    questions = [Question("biblioteca abre nueve", "a.txt", "abre a las nueve")]

    report = evaluate(FakeEmbedder(), CHUNKS, questions)

    assert report.results[0].rank == 1
    assert report.hit_at[1] == 1.0
    assert report.mrr == 1.0


def test_a_chunk_from_another_document_is_not_relevant_even_if_it_has_the_phrase():
    question = Question("garantía", "a.txt", "tres años")

    assert not is_relevant(CHUNKS[2], question)


def test_a_miss_counts_as_zero_in_hit_rate_and_mrr():
    questions = [
        Question("biblioteca abre nueve", "a.txt", "abre a las nueve"),
        Question("biblioteca abre nueve", "b.txt", "frase que no está"),
    ]

    report = evaluate(FakeEmbedder(), CHUNKS, questions)

    assert report.results[1].rank is None
    assert report.hit_at[3] == 0.5
    assert report.mrr == 0.5


def test_unanswerable_questions_are_reported_apart_and_do_not_affect_hit_rate():
    questions = [
        Question("biblioteca abre nueve", "a.txt", "abre a las nueve"),
        Question("capital de Australia", None, None),
    ]

    report = evaluate(FakeEmbedder(), CHUNKS, questions)

    assert report.n_answerable == 1
    assert report.hit_at[1] == 1.0
    assert report.unanswerable_top_score is not None
    assert "SIN respuesta" in format_report(report)


def test_every_expected_phrase_exists_in_a_chunk_of_its_document():
    """Si el troceado partiera una frase esperada, la pregunta sería imposible de acertar."""
    chunks = load_corpus()
    for question in load_questions():
        if question.document:
            assert any(is_relevant(chunk, question) for chunk in chunks), question.question


def test_dataset_has_enough_questions_and_some_without_answer():
    questions = load_questions()

    assert len([q for q in questions if q.document]) >= 20
    assert len([q for q in questions if not q.document]) >= 2


@pytest.mark.slow
def test_retrieval_quality_with_the_real_model_does_not_regress():
    from app.services.embeddings import get_embedder

    report = evaluate(get_embedder(), load_corpus(), load_questions())

    print("\n" + format_report(report))
    assert report.hit_at[3] >= 0.85
    assert report.mrr >= 0.7


@pytest.mark.slow
def test_min_score_separates_answerable_from_unanswerable_questions():
    from app.core.config import Settings
    from app.services.embeddings import get_embedder

    threshold = Settings.model_fields["min_score"].default  # el real, no el de los tests
    report = evaluate(get_embedder(), load_corpus(), load_questions())

    answerable = [r.top_score for r in report.results if r.answerable]
    unanswerable = [r.top_score for r in report.results if not r.answerable]
    assert max(unanswerable) < threshold <= min(answerable)
