from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.search import router as search_router
from app.core.config import settings
from app.services.llm import LLMError, LLMNotConfigured, LLMRefused

app = FastAPI(title="chatpdf")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
