import logging
from pathlib import Path

import pytest

from megacerebro_mcp import server
from megacerebro_mcp import settings as settings_module
from megacerebro_mcp.log import MaskingFormatter, mask_secrets, register_secrets
from megacerebro_mcp.settings import ROOT, ConfigError, Settings, load_providers


def test_yaml_has_no_secrets_and_expected_base_urls(monkeypatch, tmp_path: Path):
    monkeypatch.chdir(tmp_path)
    text = (ROOT / "config" / "providers.yaml").read_text(encoding="utf-8")
    assert "sk-" not in text and "AIza" not in text
    cfg = load_providers(ROOT / "config" / "providers.yaml")
    assert cfg.documents.allowed_dirs == [(ROOT / "documents").resolve()]
    assert {n: p.base_url for n, p in cfg.providers.items()} == {
        "deepseek": "https://api.deepseek.com",
        "openai": "https://api.openai.com/v1",
        "xai": "https://api.x.ai/v1",
        "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    }
    assert cfg.defaults.max_retries == 3


def test_invalid_config_is_reported_not_raised(tmp_path: Path, monkeypatch):
    bad = tmp_path / "providers.yaml"
    bad.write_text("providers:\n  x:\n    base_url: http://inseguro\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="base_url"):
        load_providers(bad)

    s = Settings(_env_file=None, providers_file=bad, outputs_dir=tmp_path)
    monkeypatch.setattr(server, "get_settings", lambda: s)
    server._build_app.cache_clear()
    try:
        import asyncio

        out = asyncio.run(server.list_providers())
        assert out.startswith("ERROR: Configuración inválida")
    finally:
        server._build_app.cache_clear()


def test_relative_document_directory_uses_config_project_root(tmp_path: Path):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    source = (ROOT / "config" / "providers.yaml").read_text(encoding="utf-8")
    config_file = config_dir / "providers.yaml"
    config_file.write_text(source.replace("./documents", "./private-documents"), encoding="utf-8")

    cfg = load_providers(config_file)

    assert cfg.documents.allowed_dirs == [(tmp_path / "private-documents").resolve()]


def test_installed_defaults_use_packaged_config_and_current_project(tmp_path: Path, monkeypatch):
    package_root = tmp_path / "installed" / "site-packages"
    package_config = tmp_path / "venv" / "providers.yaml"
    project = tmp_path / "project"
    package_config.parent.mkdir(parents=True)
    package_config.write_text((ROOT / "config" / "providers.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    project.mkdir()
    monkeypatch.setattr(settings_module, "SOURCE_CONFIG", package_root / "config" / "providers.yaml")
    monkeypatch.setattr(settings_module.sysconfig, "get_path", lambda name: str(tmp_path / "venv"))
    monkeypatch.chdir(project)

    settings = Settings(_env_file=None)
    cfg = load_providers(settings.providers_file)

    assert settings.providers_file == package_config
    assert settings.outputs_dir == project / "outputs"
    assert cfg.documents.allowed_dirs == [(project / "documents").resolve()]


def test_mask_secrets():
    register_secrets(["mi-clave-super-secreta-1234"])
    assert "mi-clave-super-secreta" not in mask_secrets("falló con mi-clave-super-secreta-1234")
    assert mask_secrets("Authorization: Bearer abcdef123") == "Authorization: Bearer ***"
    assert mask_secrets("usa sk-ABCDEFGHIJKLMNOPQRST ya") == "usa sk-*** ya"
    assert mask_secrets("https://x/v1?key=AIzaSyA0123456789012345678901") == "https://x/v1?key=***"


def test_custom_provider_key_from_env_is_available_and_masked(tmp_path: Path, monkeypatch):
    env_name = "MEGACEREBRO_PROVIDER_API_KEYS__CUSTOM_LLM_API_KEY"
    monkeypatch.delenv(env_name, raising=False)
    env_file = tmp_path / "custom.env"
    env_file.write_text(f"{env_name}=custom-test-secret-0123456789\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)
    secret = "custom-test-secret-0123456789"
    assert settings.key("CUSTOM_LLM_API_KEY") == secret
    assert secret in settings.secrets()
    assert secret not in repr(settings)


def test_log_formatter_masks():
    register_secrets(["fal-otra-clave-9999999999"])
    rec = logging.LogRecord("t", logging.INFO, __file__, 1, "clave=%s", ("fal-otra-clave-9999999999",), None)
    assert "fal-otra-clave" not in MaskingFormatter("%(message)s").format(rec)


def test_no_print_in_src():
    offenders = [p for p in (ROOT / "src").rglob("*.py") if "print(" in p.read_text(encoding="utf-8")]
    assert offenders == []


@pytest.mark.parametrize("broad", ["home", "root"])
def test_relative_allowed_dirs_refuse_home_or_root_base(tmp_path: Path, monkeypatch, broad: str):
    home = tmp_path / "home"
    (home / "Documents").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    base = home if broad == "home" else Path(tmp_path.anchor)

    with pytest.raises(ConfigError, match="carpeta personal o raíz"):
        load_providers(ROOT / "config" / "providers.yaml", base_dir=base)


def test_absolute_allowed_dirs_still_allowed_from_home(tmp_path: Path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    config_file = tmp_path / "providers.yaml"
    source = (ROOT / "config" / "providers.yaml").read_text(encoding="utf-8")
    config_file.write_text(source.replace("./documents", str(tmp_path / "docs")), encoding="utf-8")

    cfg = load_providers(config_file, base_dir=home)

    assert cfg.documents.allowed_dirs == [(tmp_path / "docs").resolve()]


def test_checkout_reads_env_from_checkout_root_regardless_of_cwd():
    assert Settings.model_config["env_file"] == ROOT / ".env"
