"""Configurações lidas do arquivo .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    # Pasta do cache em disco das partidas (relativa à raiz do projeto).
    # Vazio desliga o cache em disco; o cache em memória continua.
    match_cache_dir: str = "data/cache"


@lru_cache
def get_settings() -> Settings:
    return Settings()
