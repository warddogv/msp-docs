"""Configuración de la aplicación cargada desde variables de entorno."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Supabase
    supabase_url: str
    supabase_service_role_key: str
    # Opcional: solo se usa para tokens HS256 (esquema clásico). En proyectos nuevos
    # con firma asimétrica (JWKS) no hace falta.
    supabase_jwt_secret: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_bucket_documents: str = "documents"
    supabase_bucket_pages: str = "pages"

    # Gemini
    gemini_api_key: str
    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_embed_model: str = "gemini-embedding-001"
    embed_dim: int = 768

    # Pinecone
    pinecone_api_key: str
    pinecone_index: str = "msp-docs"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"
    pinecone_namespace: str = "shared"

    # App
    cors_origins: str = "http://localhost:5173"
    page_render_zoom: float = 2.0
    retrieval_top_k: int = 5

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
