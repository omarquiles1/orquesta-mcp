from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from megacerebro_mcp import server


class FakeGenai:
    """Imita client.aio.files / client.aio.models de google-genai sin red."""

    def __init__(self, fail_first_generate: bool = False) -> None:
        self.uploads: list[tuple[str, str]] = []
        self.contents: list[Any] | None = None
        self.fail = fail_first_generate
        self.aio = SimpleNamespace(
            files=SimpleNamespace(upload=self.upload, get=self.get),
            models=SimpleNamespace(generate_content=self.generate),
        )

    async def upload(self, file, config):
        self.uploads.append((file, config.mime_type))
        return SimpleNamespace(name="files/1", state=SimpleNamespace(name="PROCESSING"))

    async def get(self, name):
        return SimpleNamespace(name=name, state=SimpleNamespace(name="ACTIVE"))

    async def generate(self, model, contents):
        if self.fail:
            self.fail = False
            err = Exception("server")
            err.code = 500
            raise err
        self.contents = contents
        usage = SimpleNamespace(prompt_token_count=100, candidates_token_count=20)
        return SimpleNamespace(text="resumen", usage_metadata=usage)


@pytest.fixture
def fake(app, monkeypatch) -> FakeGenai:
    f = FakeGenai(fail_first_generate=True)
    monkeypatch.setattr(app.docs, "_factory", lambda key: f)

    async def nosleep(*_a, **_k):
        return None

    monkeypatch.setattr("megacerebro_mcp.documents.asyncio.sleep", nosleep)
    return f


async def test_success_pdf_via_files_api_and_text_inline(app, fake, allowed_dir: Path):
    pdf = allowed_dir / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    txt = allowed_dir / "b.md"
    txt.write_text("hola", encoding="utf-8")

    out = await server.analyze_documents([str(pdf), str(txt)], "¿de qué va?")
    assert out.startswith("resumen")
    assert "modelo: gemini-3.8-flash (gemini) · archivos: 2 · tokens: 100 entrada / 20 salida" in out
    assert fake.uploads == [(str(pdf.resolve()), "application/pdf")]
    assert fake.contents[-1] == "¿de qué va?"
    assert any(getattr(p, "inline_data", None) for p in fake.contents)


async def test_path_outside_allowed_dirs(app, fake, tmp_path: Path):
    outside = tmp_path / "secreto.txt"
    outside.write_text("x")
    out = await server.analyze_documents([str(outside)], "x")
    assert out.startswith("ERROR: Ruta fuera de las carpetas permitidas") and "allowed_dirs" in out
    assert fake.uploads == [] and fake.contents is None


async def test_traversal_with_dotdot_rejected(app, fake, allowed_dir: Path, tmp_path: Path):
    (tmp_path / "secreto.txt").write_text("x")
    sneaky = allowed_dir / ".." / "secreto.txt"
    assert (await server.analyze_documents([str(sneaky)], "x")).startswith("ERROR: Ruta fuera")


async def test_relative_path_rejected(app, fake):
    assert (await server.analyze_documents(["notas.txt"], "x")).startswith("ERROR: Ruta relativa")


async def test_missing_file(app, fake, allowed_dir: Path):
    out = await server.analyze_documents([str(allowed_dir / "no.pdf")], "x")
    assert out.startswith("ERROR: No existe el archivo")


async def test_file_too_big(app, fake, allowed_dir: Path):
    app.cfg.documents.max_file_mb = 0.001  # ~1 KB
    big = allowed_dir / "grande.txt"
    big.write_bytes(b"x" * 5000)
    out = await server.analyze_documents([str(big)], "x")
    assert out.startswith("ERROR: grande.txt ocupa") and "max_file_mb" in out


async def test_missing_key(app, fake, allowed_dir: Path):
    app.settings.gemini_api_key = None
    f = allowed_dir / "a.txt"
    f.write_text("x")
    out = await server.analyze_documents([str(f)], "x")
    assert out == "ERROR: Falta GEMINI_API_KEY en .env (analyze_documents). Añádela y reinicia (/mcp)."
    assert fake.uploads == [] and fake.contents is None
