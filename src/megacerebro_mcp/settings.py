"""Configuración: claves desde .env (pydantic-settings) y proveedores desde YAML."""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import AliasChoices, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


def _key(env: str):
    return Field(default=None, validation_alias=AliasChoices(env, env.lower()))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="MEGACEREBRO_",
        extra="ignore",
        populate_by_name=True,
    )

    deepseek_api_key: str | None = _key("DEEPSEEK_API_KEY")
    openai_api_key: str | None = _key("OPENAI_API_KEY")
    xai_api_key: str | None = _key("XAI_API_KEY")
    gemini_api_key: str | None = _key("GEMINI_API_KEY")
    fal_key: str | None = _key("FAL_KEY")

    providers_file: Path = ROOT / "config" / "providers.yaml"
    outputs_dir: Path = ROOT / "outputs"
    log_file: Path = ROOT / "logs" / "megacerebro.log"
    log_level: str = "INFO"

    # Límite duro de espera de cada herramienta; pasado esto, devuelve job_id.
    tool_deadline_s: float = 22.0
    # Timeout HTTP por llamada (las que siguen en segundo plano pueden durar más).
    request_timeout_s: float = 180.0
    max_retries: int = 4
    retry_base_s: float = 0.5

    def key(self, env_name: str) -> str | None:
        value = getattr(self, env_name.lower(), None)
        return value.strip() if value and value.strip() else None


class Provider(BaseModel):
    base_url: str
    api_key_env: str
    default_model: str
    models: list[str] = []


class DocumentsConfig(BaseModel):
    api_key_env: str = "GEMINI_API_KEY"
    model: str
    inline_max_mb: float = 15


class ImagesConfig(BaseModel):
    api_key_env: str = "FAL_KEY"
    queue_url: str = "https://queue.fal.run"
    default_model: str
    models: list[str] = []


class ProvidersConfig(BaseModel):
    providers: dict[str, Provider]
    documents: DocumentsConfig
    images: ImagesConfig


def load_providers(path: Path) -> ProvidersConfig:
    with open(path, encoding="utf-8") as f:
        return ProvidersConfig.model_validate(yaml.safe_load(f))


@lru_cache
def get_settings() -> Settings:
    return Settings()
