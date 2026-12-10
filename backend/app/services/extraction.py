import io

from pypdf import PdfReader


class UnsupportedContentType(ValueError):
    pass


def extract_text(data: bytes, content_type: str) -> str:
    """Devuelve el texto plano de un documento según su tipo."""
    if content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if content_type == "text/plain":
        return data.decode("utf-8-sig", errors="replace")
    raise UnsupportedContentType(f"Tipo no soportado: {content_type}")
