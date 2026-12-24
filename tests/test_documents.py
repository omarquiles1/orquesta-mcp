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


async def test_relative_path_resolves_inside_allowed_dir(app, fake, allowed_dir: Path):
    (allowed_dir / "sub").mkdir()
    (allowed_dir / "sub" / "notas.txt").write_text("hola", encoding="utf-8")
    out = await server.analyze_documents(["sub/notas.txt"], "x")
    assert out.startswith("resumen")


@pytest.mark.parametrize("raw", ["../fuera.txt", "sub/../../fuera.txt", "enlace/secreto.txt"])
async def test_relative_path_cannot_escape_allowed_dir(app, fake, allowed_dir: Path, raw: str):
    outside = allowed_dir.parent / "fuera"
    outside.mkdir()
    (outside / "secreto.txt").write_text("x", encoding="utf-8")
    (allowed_dir.parent / "fuera.txt").write_text("x", encoding="utf-8")
    (allowed_dir / "sub").mkdir()
    (allowed_dir / "enlace").symlink_to(outside, target_is_directory=True)
    out = await server.analyze_documents([raw], "x")
    assert out.startswith("ERROR: Ruta fuera de las carpetas permitidas")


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


class ReportingGenai(FakeGenai):
    """Gemini informa otro ID de modelo y tokens de razonamiento aparte."""

    def __init__(self, usage: SimpleNamespace, model_version: str | None) -> None:
        super().__init__()
        self.usage, self.model_version = usage, model_version

    async def generate(self, model, contents):
        return SimpleNamespace(text="ok", usage_metadata=self.usage, model_version=self.model_version)


async def test_reported_model_and_thinking_tokens_use_requested_price(app, monkeypatch, allowed_dir: Path):
    usage = SimpleNamespace(prompt_token_count=100, candidates_token_count=20, thoughts_token_count=30)
    monkeypatch.setattr(app.docs, "_factory", lambda key: ReportingGenai(usage, "gemini-3.8-flash-001"))
    doc = allowed_dir / "n.txt"
    doc.write_text("hola", encoding="utf-8")

    out = await server.analyze_documents([str(doc)], "?")

    requested = app.cfg.documents.model
    precio = app.cfg.providers["gemini"].pricing[requested]
    fila = app.gasto.filas()[0]
    assert "proveedor informó 'gemini-3.8-flash-001'" in out and "50 salida" in out
    assert fila["modelo"] == "gemini-3.8-flash-001" and fila["modelo_solicitado"] == requested
    assert fila["modelo_tarifa"] == requested and fila["salida"] == 50
    assert fila["coste_usd"] == round((100 * precio.input + 50 * precio.output) / 1_000_000, 9)


async def test_zero_output_tokens_are_counted_not_unknown(app, monkeypatch, allowed_dir: Path):
    usage = SimpleNamespace(prompt_token_count=10, candidates_token_count=0)
    monkeypatch.setattr(app.docs, "_factory", lambda key: ReportingGenai(usage, None))
    doc = allowed_dir / "z.txt"
    doc.write_text("hola", encoding="utf-8")

    out = await server.analyze_documents([str(doc)], "?")

    fila = app.gasto.filas()[0]
    assert "AVISO" not in out and "0 salida" in out
    assert fila["salida"] == 0 and fila["coste_usd"] is not None and "modelo_solicitado" not in fila


async def test_list_providers_flags_missing_document_folder(app, allowed_dir: Path):
    assert "(no existe" not in await server.list_providers()
    app.cfg.documents.allowed_dirs = [allowed_dir / "falta"]
    assert "falta (no existe: créala)" in await server.list_providers()


async def test_large_document_reservation_blocks_before_calling_gemini(app, fake, allowed_dir: Path):
    doc = allowed_dir / "grande.txt"
    doc.write_text("x" * 2_000_000, encoding="utf-8")
    app.cfg.defaults.presupuesto_diario_usd = 0.10

    out = await server.analyze_documents(["grande.txt"], "?")

    assert out.startswith("ERROR: Presupuesto diario agotado") and fake.contents is None
    assert app.gasto._reservas == {}



def test_pdf_reservation_counts_pages_not_bytes(tmp_path: Path):
    from megacerebro_mcp.documents import TOKENS_PAGINA_PDF, tokens_maximos
    pdf = tmp_path / "tres.pdf"
    pdf.write_bytes(b"%PDF-1.4 " + b"<< /Type /Pages >> " + b"<< /Type /Page >> " * 3 + b"x" * 5_000_000)
    assert tokens_maximos(pdf) == 3 * TOKENS_PAGINA_PDF          # 5 MB de relleno no cuentan
    compressed = tmp_path / "comprimido.pdf"
    compressed.write_bytes(b"%PDF-1.7 objstm")
    assert tokens_maximos(compressed) == 1000 * TOKENS_PAGINA_PDF  # sin páginas visibles: peor caso


async def test_small_pdf_fits_a_modest_cap(app, fake, allowed_dir: Path):
    pdf = allowed_dir / "contrato.pdf"
    pdf.write_bytes(b"%PDF-1.4 " + b"<< /Type /Page >> " * 10 + b"x" * 3_000_000)
    app.cfg.defaults.presupuesto_diario_usd = 0.10
    out = await server.analyze_documents(["contrato.pdf"], "?")
    assert out.startswith("resumen")
