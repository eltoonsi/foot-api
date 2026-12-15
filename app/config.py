from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Chaîne SQLAlchemy, ex. postgresql+psycopg://user:pass@host:5432/postgres
    database_url: str = "postgresql+psycopg://postgres@localhost:5432/foot"
    # Secret JWT du projet Supabase (Settings > API > JWT secret), HS256.
    supabase_jwt_secret: str = "change-me"
    supabase_jwt_audience: str = "authenticated"


@lru_cache
def get_settings() -> Settings:
    return Settings()
