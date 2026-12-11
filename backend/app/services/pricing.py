from app.services.llm import LLMUsage

# USD por millón de tokens: (entrada, salida, lectura de caché, escritura de caché).
# Fuente: tabla de modelos de la API de Anthropic (consultada el 2026-11-03). Los precios
# cambian: si se usa otro modelo o suben, hay que actualizar esta tabla.
PRICES_PER_MTOK: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-opus-5": (5.00, 25.00, 0.25, 6.25),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5": (2.00, 10.00, 0.20, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}


def estimate_cost(usage: LLMUsage) -> float | None:
    """Coste estimado en USD de una llamada, o None si no conocemos el precio del modelo."""
    prices = PRICES_PER_MTOK.get(usage.model)
    if prices is None:
        return None
    price_in, price_out, price_cache_read, price_cache_write = prices
    return (
        usage.input_tokens * price_in
        + usage.output_tokens * price_out
        + usage.cache_read_tokens * price_cache_read
        + usage.cache_write_tokens * price_cache_write
    ) / 1_000_000
