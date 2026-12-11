from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str = "postgresql+psycopg://chatpdf:chatpdf@localhost:5433/chatpdf"
    redis_url: str = "redis://localhost:6379/0"
    # Orígenes del frontend permitidos, separados por comas.
    cors_origins: str = "http://localhost:5173"
    max_upload_bytes: int = 10 * 1024 * 1024

    # El modelo de embeddings solo "lee" ~128 tokens por trozo (unos 500 caracteres en
    # español), así que los trozos se ajustan a ese límite. Si se cambia de modelo, revisar
    # estos valores y EMBEDDING_DIM en app/services/embeddings.py.
    chunk_size: int = 500
    chunk_overlap: int = 80
    # Similitud coseno mínima para considerar relevante un fragmento. Medido con evals/: las
    # preguntas sin respuesta llegan a 0,21 y las que sí la tienen empiezan en 0,27.
    min_score: float = 0.22

    # Secreto para firmar los JWT (variable JWT_SECRET). Sin él no se pueden emitir tokens.
    jwt_secret: str = ""
    access_token_minutes: int = 60
    # Emails (separados por comas) que al registrarse reciben el rol admin.
    admin_emails: str = ""

    # Se lee de la variable de entorno ANTHROPIC_API_KEY. Nunca se guarda en el repositorio.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-5"
    anthropic_max_tokens: int = 16000
    # low: suficiente para responder con fragmentos ya recuperados y barato.
    anthropic_effort: str = "low"

    @property
    def admin_email_list(self) -> list[str]:
        return [email.strip().lower() for email in self.admin_emails.split(",") if email.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
