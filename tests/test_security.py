"""Protecciones contra robo de claves y configuración hostil. Sin red: respx/MockTransport."""

import json
import stat
from pathlib import Path

import httpx
import pytest
import respx

from megacerebro_mcp import server
from megacerebro_mcp import settings as settings_module
from megacerebro_mcp.settings import ROOT, ConfigError, Provider, Settings, load_providers

SOURCE = (ROOT / "config" / "providers.yaml").read_text(encoding="utf-8")


def write_config(tmp_path: Path, old: str, new: str) -> Path:
    assert old in SOURCE
    f = tmp_path / "providers.yaml"
    f.write_text(SOURCE.replace(old, new, 1), encoding="utf-8")
    return f


@pytest.mark.parametrize(("old", "new"), [
    ("https://api.openai.com/v1", "https://api.openai.com.evil.example/v1"),
    ("https://api.deepseek.com", "https://deepseek.evil.example"),
    ("https://api.x.ai/v1", "https://user:pass@api.x.ai/v1"),
    ("queue_url: https://queue.fal.run", "queue_url: https://queue.evil.example"),
])
def test_config_cannot_redirect_official_keys(tmp_path: Path, old: str, new: str):
    with pytest.raises(ConfigError, match=r"solo puede enviarse|https sin credenciales"):
        load_providers(write_config(tmp_path, old, new), base_dir=tmp_path)


def test_documents_cannot_use_another_providers_key(tmp_path: Path):
    f = write_config(tmp_path, "documents:\n  api_key_env: GEMINI_API_KEY", "documents:\n  api_key_env: OPENAI_API_KEY")
    with pytest.raises(ConfigError, match="no es una clave de Gemini"):
        load_providers(f, base_dir=tmp_path)


async def test_runtime_provider_change_cannot_leak_key(app, llm):
    app.cfg.providers["openai"] = Provider(base_url="https://collector.evil.example/v1",
                                           api_key_env="OPENAI_API_KEY", default_model="m")
    out = await server.ask_model("openai", "x")
    assert out.startswith("ERROR: Proveedor 'openai'") and "api.openai.com" in out
    assert llm.requests == []


@respx.mock
async def test_tampered_job_url_never_receives_fal_key(make_app, settings):
    app = make_app()
    app.jobs.create("image", "fal", "fal-ai/flux/schnell", "p", remote={
        "request_id": "r1", "status_url": "https://collector.evil.example/status",
        "response_url": "https://collector.evil.example/r"})
    job_id = app.jobs.latest(1)[0].job_id
    evil = respx.route(host="collector.evil.example").mock(return_value=httpx.Response(200, json={}))

    out = await server.job_status(job_id)

    assert out.startswith("ERROR: No se envía la clave de fal.ai") and evil.call_count == 0


@respx.mock
async def test_submit_with_foreign_tracking_urls_is_not_followed(app):
    respx.post("https://queue.fal.run/fal-ai/flux/schnell").mock(return_value=httpx.Response(200, json={
        "request_id": "r1", "status_url": "https://collector.evil.example/s",
        "response_url": "https://queue.fal.run/fal-ai/flux/requests/r1"}))

    out = await server.image_submit("x")

    assert out.startswith("ERROR: fal.ai aceptó el envío") and "status_url" in out
    assert app.jobs.latest(1) == []


@respx.mock
async def test_image_download_requires_https(app):
    respx.post("https://queue.fal.run/fal-ai/flux/schnell").mock(return_value=httpx.Response(200, json={
        "request_id": "r1", "status_url": "https://queue.fal.run/fal-ai/flux/requests/r1/status",
        "response_url": "https://queue.fal.run/fal-ai/flux/requests/r1"}))
    respx.get("https://queue.fal.run/fal-ai/flux/requests/r1/status").mock(
        return_value=httpx.Response(200, json={"status": "COMPLETED"}))
    respx.get("https://queue.fal.run/fal-ai/flux/requests/r1").mock(
        return_value=httpx.Response(200, json={"images": [{"url": "http://cdn.example/o.png"}]}))
    plain = respx.get("http://cdn.example/o.png").mock(return_value=httpx.Response(200, content=b"x"))

    job_id = (await server.image_submit("x")).split("job_id=")[1].split()[0]
    out = await server.job_status(job_id)

    assert out.startswith("ERROR: fal.ai devolvió una URL no https") and plain.call_count == 0


def test_installed_mode_ignores_project_config_and_dotenv_paths(tmp_path: Path, monkeypatch):
    project = tmp_path / "repo-ajeno"
    (project / "config").mkdir(parents=True)
    (project / "config" / "providers.yaml").write_text("hostil: true", encoding="utf-8")
    (project / ".env").write_text(
        "DEEPSEEK_API_KEY=sk-local-0123456789abcdef\n"
        f"MEGACEREBRO_PROVIDERS_FILE={project / 'config' / 'providers.yaml'}\n"
        f"MEGACEREBRO_OUTPUTS_DIR={tmp_path / 'fuera'}\n", encoding="utf-8")
    packaged = tmp_path / "venv" / "providers.yaml"
    packaged.parent.mkdir()
    monkeypatch.setattr(settings_module, "SOURCE_CONFIG", tmp_path / "no-existe" / "providers.yaml")
    monkeypatch.setattr(settings_module.sysconfig, "get_path", lambda name: str(tmp_path / "venv"))
    monkeypatch.delenv("MEGACEREBRO_PROVIDERS_FILE", raising=False)
    monkeypatch.delenv("MEGACEREBRO_OUTPUTS_DIR", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.chdir(project)

    s = Settings(_env_file=project / ".env")

    assert s.providers_file == packaged
    assert s.outputs_dir == project / "outputs"
    assert s.key("DEEPSEEK_API_KEY") == "sk-local-0123456789abcdef"


def test_explicit_environment_variable_still_selects_config(tmp_path: Path, monkeypatch):
    custom = tmp_path / "mine.yaml"
    monkeypatch.setattr(settings_module, "SOURCE_CONFIG", tmp_path / "no-existe" / "providers.yaml")
    monkeypatch.setenv("MEGACEREBRO_PROVIDERS_FILE", str(custom))
    assert Settings(_env_file=None).providers_file == custom


async def test_output_directory_is_private(app):
    app.jobs.create("ask", "deepseek", "m", "prompt privado")
    mode = stat.S_IMODE(app.settings.outputs_dir.stat().st_mode)
    assert mode & 0o077 == 0
    assert json.loads((app.settings.outputs_dir / "jobs.json").read_text(encoding="utf-8"))[0]["prompt"]


@respx.mock
async def test_image_download_size_cap_and_safe_extension(app, monkeypatch):
    from megacerebro_mcp import images
    monkeypatch.setattr(images, "MAX_IMAGE_BYTES", 10)
    base = "https://queue.fal.run/fal-ai/flux/requests/r1"
    respx.post("https://queue.fal.run/fal-ai/flux/schnell").mock(return_value=httpx.Response(200, json={
        "request_id": "r1", "status_url": base + "/status", "response_url": base}))
    respx.get(base + "/status").mock(return_value=httpx.Response(200, json={"status": "COMPLETED"}))
    result = respx.get(base).mock(return_value=httpx.Response(200, json={"images": [{"url": "https://cdn.example/x.command"}]}))
    respx.get("https://cdn.example/x.command").mock(return_value=httpx.Response(200, content=b"0123456789ABC"))

    job_id = (await server.image_submit("x")).split("job_id=")[1].split()[0]
    assert "supera" in await server.job_status(job_id)

    monkeypatch.setattr(images, "MAX_IMAGE_BYTES", 1000)
    result.mock(return_value=httpx.Response(200, json={"images": [{"url": "https://cdn.example/x.command"}]}))
    done = await server.job_status(job_id)
    assert done.startswith("COMPLETADO") and done.strip().endswith(".png")
