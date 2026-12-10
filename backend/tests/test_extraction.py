import io

import pytest
from pypdf import PdfWriter

from app.services.extraction import UnsupportedContentType, extract_text


def test_extract_text_from_plain_text():
    assert extract_text("hola ñandú".encode(), "text/plain") == "hola ñandú"


def test_extract_text_strips_utf8_bom():
    # Los .txt creados en Windows suelen empezar con BOM; no debe colarse en el texto.
    assert extract_text("﻿hola".encode(), "text/plain") == "hola"


def test_extract_text_from_pdf_without_text_returns_empty():
    buffer = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buffer)

    assert extract_text(buffer.getvalue(), "application/pdf").strip() == ""


def test_extract_text_rejects_unknown_type():
    with pytest.raises(UnsupportedContentType):
        extract_text(b"x", "image/png")
