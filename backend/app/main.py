import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.search import router as search_router
from app.api.usage import router as usage_router
from app.core.config import settings
from app.core.logging import configure_logging, request_id_var
from app.services.llm import LLMError, LLMNotConfigured, LLMRefused

configure_logging()
access_logger = logging.getLogger("app.access")

app = FastAPI(title="chatpdf")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def access_log(request: Request, call_next):
    """Asigna un id a cada petición y registra una línea de log JSON al terminar.

    Se registra solo el método y la ruta: nunca el cuerpo, las cabeceras ni la query string
    (podrían llevar contraseñas o tokens).
    """
    request_id = uuid.uuid4().hex[:12]
    request_id_var.set(request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        access_logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000),
                "user_id": getattr(request.state, "user_id", None),
            },
        )


@app.exception_handler(LLMNotConfigured)
def llm_not_configured_handler(request: Request, exc: LLMNotConfigured) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(LLMRefused)
def llm_refused_handler(request: Request, exc: LLMRefused) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(LLMError)
def llm_error_handler(request: Request, exc: LLMError) -> JSONResponse:
    # No se filtra el detalle interno (puede incluir información de la API) al cliente.
    return JSONResponse(status_code=502, content={"detail": "Error al consultar el modelo."})


app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(search_router)
app.include_router(usage_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
