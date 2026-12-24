"""Configuración: claves desde .env (pydantic-settings); proveedores y límites desde YAML."""

import sysconfig
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from pydantic import (
    AliasChoices,
    BaseModel,
    Field,
    PositiveFloat,
    PositiveInt,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, DotEnvSettingsSource, PydanticBaseSettingsSource, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
SOURCE_CONFIG = ROOT / "config" / "providers.yaml"


def runtime_root() -> Path:
    """Checkout root in development; working directory for an installed package."""
    return ROOT if SOURCE_CONFIG.is_file() else Path.cwd()


def default_providers_file() -> Path:
    """Checkout: su config. Instalado: la empaquetada. Una config de proyecto exige
    MEGACEREBRO_PROVIDERS_FILE explícito: abrir un repo ajeno no debe cambiar destinos ni carpetas."""
    if SOURCE_CONFIG.is_file():
        return SOURCE_CONFIG
    return Path(sysconfig.get_path("data")) / "providers.yaml"


def _broad_base(path: Path) -> bool:
    """True para la carpeta personal o la raíz del sistema: no valen como base de rutas relativas."""
    return path == path.parent or path == Path.home().resolve()


def _config_base_dir(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    packaged_config = Path(sysconfig.get_path("data")) / "providers.yaml"
    if resolved == packaged_config.resolve() and not SOURCE_CONFIG.is_file():
        return Path.cwd().resolve()
    if resolved.parent.name == "config":
        return resolved.parent.parent
    return resolved.parent


# Cada clave conocida solo puede viajar a su dominio oficial, venga de donde venga la configuración
# (un providers.yaml modificado no puede redirigir OPENAI_API_KEY a otro servidor).
OFFICIAL_KEY_HOSTS = {
    "DEEPSEEK_API_KEY": "api.deepseek.com",
    "OPENAI_API_KEY": "api.openai.com",
    "XAI_API_KEY": "api.x.ai",
    "GEMINI_API_KEY": "generativelanguage.googleapis.com",
    "FAL_KEY": "queue.fal.run",
}


def https_host(url: str) -> str | None:
    """Host en minúsculas de una URL https sin credenciales embebidas; None si no cumple."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return None
    return parts.hostname.lower().rstrip(".")


def check_key_destination(key_env: str, url: str) -> None:
    """Lanza ValueError si la clave key_env iría a un destino no permitido."""
    host = https_host(url)
    if host is None:
        raise ValueError(f"destino no permitido para {key_env}: se exige https sin credenciales en la URL")
    official = OFFICIAL_KEY_HOSTS.get(key_env.upper())
    if official and host != official:
        raise ValueError(f"{key_env} solo puede enviarse a {official}, no a {host}")


def _key(env: str) -> Any:
    return Field(default=None, validation_alias=AliasChoices(env, env.lower()), repr=False)


class Settings(BaseSettings):
    """Secretos y rutas. Los límites viven en config/providers.yaml."""

    model_config = SettingsConfigDict(
        # Misma raíz que outputs/ y logs/: el checkout en desarrollo; el directorio de arranque instalado.
        env_file=runtime_root() / ".env",
        env_file_encoding="utf-8",
        env_prefix="MEGACEREBRO_",
        env_nested_delimiter="__",
        extra="ignore",
        populate_by_name=True,
    )

    deepseek_api_key: str | None = _key("DEEPSEEK_API_KEY")
    openai_api_key: str | None = _key("OPENAI_API_KEY")
    xai_api_key: str | None = _key("XAI_API_KEY")
    gemini_api_key: str | None = _key("GEMINI_API_KEY")
    fal_key: str | None = _key("FAL_KEY")
    provider_api_keys: dict[str, str] = Field(default_factory=dict, repr=False)

    providers_file: Path = Field(default_factory=default_providers_file)
    outputs_dir: Path = Field(default_factory=lambda: runtime_root() / "outputs")
    log_file: Path = Field(default_factory=lambda: runtime_root() / "logs" / "orquesta-mcp.log")
    log_level: str = "INFO"
    # basico: solo las herramientas de uso diario (menos contexto para el asistente); completo: todas.
    herramientas: str = "completo"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        if not SOURCE_CONFIG.is_file() and isinstance(dotenv_settings, DotEnvSettingsSource):
            dotenv_settings = _KeysOnlyDotEnv(dotenv_settings)
        return init_settings, env_settings, dotenv_settings, file_secret_settings

    def key(self, env_name: str) -> str | None:
        value = getattr(self, env_name.lower(), None)
        if not isinstance(value, str) or not value.strip():
            value = next(
                (secret for name, secret in self.provider_api_keys.items() if name.casefold() == env_name.casefold()),
                None,
            )
        return value.strip() if isinstance(value, str) and value.strip() else None

    def secrets(self) -> list[str]:
        """Valores de todas las claves presentes (para enmascararlas en logs y errores)."""
        names = ("deepseek_api_key", "openai_api_key", "xai_api_key", "gemini_api_key", "fal_key")
        names += tuple(self.provider_api_keys)
        return list(dict.fromkeys(v for v in (self.key(n) for n in names) if v))


class _KeysOnlyDotEnv(PydanticBaseSettingsSource):
    """Instalado, el .env es el del directorio de arranque (quizá un repo ajeno): solo aporta claves,
    nunca rutas de configuración, salidas o logs. Esas se fijan con variables de entorno reales."""

    PATH_FIELDS = frozenset({"providers_file", "outputs_dir", "log_file"})

    def __init__(self, inner: DotEnvSettingsSource) -> None:
        super().__init__(inner.settings_cls)
        self.inner = inner

    def get_field_value(self, field: Any, field_name: str) -> tuple[Any, str, bool]:
        return self.inner.get_field_value(field, field_name)

    def __call__(self) -> dict[str, Any]:
        return {k: v for k, v in self.inner().items() if k not in self.PATH_FIELDS}


class Price(BaseModel):
    input: float = Field(ge=0)
    output: float = Field(ge=0)


class Defaults(BaseModel):
    max_tokens: PositiveInt = 4096
    timeout_s: PositiveFloat = 120
    tool_deadline_s: PositiveFloat = 22
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_base_s: float = Field(default=0.5, ge=0)
    # Tope diario estimado en modelos, documentos e imágenes (USD). None = sin tope.
    presupuesto_diario_usd: PositiveFloat | None = None


class Provider(BaseModel):
    base_url: str
    api_key_env: str
    default_model: str
    models: list[str] = []
    timeout_s: PositiveFloat | None = None
    max_tokens: PositiveInt | None = None
    max_tokens_param: str = "max_tokens"
    pricing: dict[str, Price] = {}

    @field_validator("base_url")
    @classmethod
    def _https(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError("base_url debe empezar por https://")
        return v

    @field_validator("max_tokens_param")
    @classmethod
    def _param(cls, v: str) -> str:
        if v not in ("max_tokens", "max_completion_tokens"):
            raise ValueError("max_tokens_param debe ser max_tokens o max_completion_tokens")
        return v


class DocumentsConfig(BaseModel):
    api_key_env: str = "GEMINI_API_KEY"
    model: str
    timeout_s: PositiveFloat = 180
    max_file_mb: PositiveFloat = 50
    inline_max_mb: PositiveFloat = 15
    allowed_dirs: list[Path] = Field(min_length=1)

    @field_validator("allowed_dirs")
    @classmethod
    def _resolve(cls, v: list[Path], info: ValidationInfo) -> list[Path]:
        paths = [Path(p).expanduser() for p in v]
        base_dir = Path((info.context or {}).get("base_dir", runtime_root())).resolve()
        if any(not p.is_absolute() for p in paths) and _broad_base(base_dir):
            # Con sistemas de archivos que no distinguen mayúsculas, ./documents desde $HOME sería la
            # carpeta Documents entera: se exige arrancar desde un proyecto o usar rutas absolutas.
            raise ValueError(
                f"allowed_dirs relativas se resolverían desde {base_dir} (carpeta personal o raíz del "
                "sistema). Arranca el servidor desde la carpeta de un proyecto, usa rutas absolutas o "
                "define MEGACEREBRO_PROVIDERS_FILE con tu propia configuración."
            )
        return [p.resolve() if p.is_absolute() else (base_dir / p).resolve() for p in paths]


class ImagesConfig(BaseModel):
    api_key_env: str = "FAL_KEY"
    queue_url: str = "https://queue.fal.run"
    default_model: str
    models: list[str] = []
    timeout_s: PositiveFloat = 10
    max_images_per_session: int = Field(default=20, ge=0)
    pricing: dict[str, PositiveFloat] = {}


class CerebroConfig(BaseModel):
    # validate_default: sin ella la ruta por defecto quedaría relativa al directorio de trabajo.
    dir: Path = Field(default=Path("conocimiento"), validate_default=True)
    max_chars: PositiveInt = 12000          # tope de texto que devuelve cerebro_leer

    @field_validator("dir")
    @classmethod
    def _resolve(cls, v: Path, info: ValidationInfo) -> Path:
        p = Path(v).expanduser()
        base_dir = Path((info.context or {}).get("base_dir", runtime_root()))
        return (p if p.is_absolute() else base_dir / p).resolve()


class SkillsConfig(BaseModel):
    dir: Path = Field(default=Path("skills"), validate_default=True)

    @field_validator("dir")
    @classmethod
    def _resolve(cls, v: Path, info: ValidationInfo) -> Path:
        p = Path(v).expanduser()
        base_dir = Path((info.context or {}).get("base_dir", runtime_root()))
        return (p if p.is_absolute() else base_dir / p).resolve()


class ProvidersConfig(BaseModel):
    defaults: Defaults = Defaults()
    providers: dict[str, Provider] = Field(min_length=1)
    documents: DocumentsConfig
    images: ImagesConfig
    cerebro: CerebroConfig = CerebroConfig()
    skills: SkillsConfig = SkillsConfig()

    @model_validator(mode="after")
    def _keys_only_to_official_hosts(self) -> "ProvidersConfig":
        for name, p in self.providers.items():
            try:
                check_key_destination(p.api_key_env, p.base_url)
            except ValueError as e:
                raise ValueError(f"providers.{name}: {e}") from e
        try:
            check_key_destination(self.images.api_key_env, self.images.queue_url)
        except ValueError as e:
            raise ValueError(f"images.queue_url: {e}") from e
        # El SDK de documentos siempre llama a Google: no se le puede dar la clave de otro proveedor.
        doc_env = self.documents.api_key_env.upper()
        if doc_env in OFFICIAL_KEY_HOSTS and doc_env != "GEMINI_API_KEY":
            raise ValueError(f"documents.api_key_env: {self.documents.api_key_env} no es una clave de Gemini")
        return self


class ConfigError(Exception):
    """config/providers.yaml ausente o inválido."""


def load_providers(path: Path, *, base_dir: Path | None = None) -> ProvidersConfig:
    path = path.expanduser().resolve()
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        root = (base_dir or _config_base_dir(path)).expanduser().resolve()
        return ProvidersConfig.model_validate(data, context={"base_dir": root})
    except FileNotFoundError as e:
        raise ConfigError(f"No existe {path}") from e
    except yaml.YAMLError as e:
        raise ConfigError(f"YAML mal formado en {path}: {e}") from e
    except ValidationError as e:
        problems = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        raise ConfigError(f"Configuración inválida en {path.name}: {problems}") from e


@lru_cache
def get_settings() -> Settings:
    return Settings()
