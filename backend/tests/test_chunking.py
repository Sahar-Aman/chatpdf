from itertools import pairwise

import pytest

from app.services.chunking import chunk_text

PROSE = " ".join(f"palabra{i}" for i in range(400))


def reconstruct(chunks: list[str], overlap: int) -> str:
    return chunks[0] + "".join(chunk[overlap:] for chunk in chunks[1:])


@pytest.mark.parametrize("text", ["", "   ", "\n\t  \n"])
def test_empty_or_blank_text_returns_no_chunks(text: str):
    assert chunk_text(text) == []


def test_short_text_is_a_single_chunk():
    assert chunk_text("hola mundo", chunk_size=100, overlap=10) == ["hola mundo"]


def test_every_chunk_respects_max_size():
    chunks = chunk_text(PROSE, chunk_size=120, overlap=20)

    assert len(chunks) > 1
    assert all(len(chunk) <= 120 for chunk in chunks)


def test_consecutive_chunks_share_the_overlap():
    chunks = chunk_text(PROSE, chunk_size=120, overlap=20)

    for current, following in pairwise(chunks):
        assert current[-20:] == following[:20]


def test_no_text_is_lost():
    chunks = chunk_text(PROSE, chunk_size=120, overlap=20)

    assert reconstruct(chunks, overlap=20) == PROSE


def test_does_not_cut_words_when_there_is_whitespace_to_cut_at():
    chunks = chunk_text(PROSE, chunk_size=120, overlap=20)

    assert all(chunk[-1].isspace() for chunk in chunks[:-1])


def test_text_without_whitespace_is_cut_hard_and_still_respects_size():
    text = "x" * 1000

    chunks = chunk_text(text, chunk_size=100, overlap=10)

    assert all(len(chunk) <= 100 for chunk in chunks)
    assert reconstruct(chunks, overlap=10) == text


def test_no_chunk_is_blank():
    text = "inicio" + " " * 500 + "final"

    chunks = chunk_text(text, chunk_size=100, overlap=10)

    assert all(chunk.strip() for chunk in chunks)


def test_zero_overlap_is_allowed():
    chunks = chunk_text(PROSE, chunk_size=120, overlap=0)

    assert "".join(chunks) == PROSE


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [(100, 100), (100, 150), (100, -1), (0, 0), (-5, 0)],
)
def test_invalid_parameters_raise_value_error(chunk_size: int, overlap: int):
    with pytest.raises(ValueError):
        chunk_text("texto cualquiera", chunk_size=chunk_size, overlap=overlap)
