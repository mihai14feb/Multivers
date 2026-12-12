from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Valorile vin din variabilele de mediu (vezi .env.example din rădăcină)."""

    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")

    database_url: str = "sqlite:///./data/multivers.db"
    redis_url: str = "redis://127.0.0.1:6379/0"

    # stocarea fișierelor: „local” (pe disc, implicit) sau „s3” (server compatibil S3)
    multivers_storage: str = "local"
    multivers_storage_dir: str = "data/obiecte"  # relativ la rădăcina repo-ului
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "multivers"
    minio_secret_key: str = "multivers-secret"
    minio_bucket: str = "multivers"
    minio_secure: bool = False

    anthropic_api_key: str | None = None
    claude_model: str = "claude-sonnet-5-5"

    # adresa interfeței: pentru CORS și pentru linkul de aprobare trimis artistului
    public_web_url: str = "http://localhost:3000"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    # adresele private din rețeaua locală, pe orice port
    cors_origin_regex: str = r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?"

    # încarcă datele demo („Noapte pe A2”) când baza e goală
    seed_demo: bool = True
    max_upload_mb: int = 300


@lru_cache
def get_settings() -> Settings:
    return Settings()
