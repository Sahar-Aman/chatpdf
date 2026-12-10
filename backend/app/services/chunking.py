def chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """Divide `text` en trozos de como máximo `chunk_size` caracteres para indexarlos en el RAG.

    Es una ventana deslizante: cada trozo empieza `overlap` caracteres antes del final del
    anterior, de modo que una idea cortada en la frontera aparece entera en alguno de los dos.

    - Siempre que haya un espacio o salto de línea donde cortar, no se parte una palabra
      (el trozo termina justo después del espacio). Si no lo hay (p. ej. una cadena sin
      espacios), se corta en seco al llegar a `chunk_size`.
    - Los trozos no se recortan (`strip`), así que quitando el solape de cada uno se
      reconstruye el texto original.
    - Texto vacío o en blanco devuelve una lista vacía, y se descartan trozos en blanco.
    - Lanza `ValueError` si `overlap` no está en `[0, chunk_size)`; de lo contrario la
      ventana no avanzaría.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size debe ser positivo")
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap debe cumplir 0 <= overlap < chunk_size")
    if not text.strip():
        return []

    length = len(text)
    chunks: list[str] = []
    start = 0

    while start < length:
        end = min(start + chunk_size, length)

        if end < length:
            # Buscar dónde cortar sin partir una palabra. El corte debe quedar por
            # delante de start + overlap para que la ventana siempre avance.
            lowest_cut = start + overlap + 1
            cut = max(text.rfind(" ", lowest_cut, end), text.rfind("\n", lowest_cut, end))
            if cut != -1:
                end = cut + 1

        piece = text[start:end]
        if piece.strip():
            chunks.append(piece)

        if end >= length:
            break
        start = end - overlap

    return chunks
