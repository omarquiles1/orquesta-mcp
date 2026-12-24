import io
import os
from pathlib import Path

import pytest

from megacerebro_mcp import doctor
from megacerebro_mcp.settings import ROOT, Settings


def make(tmp_path: Path, monkeypatch, **keys) -> Settings:
    cfg = tmp_path / "config" / "providers.yaml"
    cfg.parent.mkdir()
    cfg.write_text((ROOT / "config" / "providers.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    return Settings(_env_file=None, providers_file=cfg, outputs_dir=tmp_path / "out", **keys)


def test_check_reports_without_revealing_keys(tmp_path: Path, monkeypatch):
    secret = "sk-test-doctor-0123456789abcdef"
    s = make(tmp_path, monkeypatch, deepseek_api_key=secret)
    buf = io.StringIO()
    assert doctor.run(s, buf) == 0
    text = buf.getvalue()
    assert secret not in text and "DEEPSEEK_API_KEY" in text
    assert "La carpeta permitida no existe" in text and "Sin tope diario" in text


def test_check_flags_invalid_config(tmp_path: Path, monkeypatch):
    bad = tmp_path / "bad.yaml"
    bad.write_text("providers: {}", encoding="utf-8")
    buf = io.StringIO()
    assert doctor.run(Settings(_env_file=None, providers_file=bad), buf) == 1
    assert "[ERROR] Configuración" in buf.getvalue()


@pytest.mark.skipif(os.name == "nt", reason="permisos POSIX")
def test_check_warns_about_world_readable_env(tmp_path: Path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("", encoding="utf-8")
    env.chmod(0o644)
    monkeypatch.setitem(Settings.model_config, "env_file", env)
    buf = io.StringIO()
    doctor.run(make(tmp_path, monkeypatch), buf)
    assert "chmod 600" in buf.getvalue()
