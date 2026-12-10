def chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """Divide `text` en trozos para indexarlos en el RAG.

    TODO(Sahar): implementar. Requisitos que deben cumplirse (y tener test):

    - Cada trozo mide como máximo `chunk_size` caracteres.
    - Trozos consecutivos comparten `overlap` caracteres, para no cortar una
      idea justo en la frontera entre dos trozos.
    - Texto vacío o solo espacios -> lista vacía.
    - Texto más corto que `chunk_size` -> un único trozo.
    - Sin trozos vacíos ni que sean solo espacios.
    - `overlap` debe ser menor que `chunk_size`; si no, lanzar ValueError
      (de lo contrario el bucle no avanza nunca).
    - No se pierde texto: la unión de los trozos (quitando los solapes)
      reconstruye el original.

    Mejora opcional, cuando lo básico esté con tests: no cortar a mitad de
    palabra o de frase.
    """
    raise NotImplementedError
