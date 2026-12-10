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

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
