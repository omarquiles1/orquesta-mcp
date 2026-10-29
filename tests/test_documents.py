from types import SimpleNamespace

from megacerebro_mcp import server


class FakeGenai:
    """Imita client.aio.files / client.aio.models de google-genai sin red."""

    def __init__(self, fail_first_generate=False):
        self.uploads, self.contents, self.fail = [], None, fail_first_generate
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
        return SimpleNamespace(text="resumen")


async def test_pdf_uses_files_api_and_text_inline(app, tmp_path, monkeypatch):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    txt = tmp_path / "b.md"
    txt.write_text("hola", encoding="utf-8")
    fake = FakeGenai(fail_first_generate=True)
    monkeypatch.setattr(app.docs, "_factory", lambda key: fake)
    monkeypatch.setattr("asyncio.sleep", _nosleep)

    out = await server.analyze_documents([str(pdf), str(txt)], "¿de qué va?")
    assert out == "resumen"
    assert fake.uploads == [(str(pdf.resolve()), "application/pdf")]
    assert fake.contents[-1] == "¿de qué va?"
    assert any(getattr(p, "inline_data", None) for p in fake.contents)


async def test_missing_file(app):
    out = await server.analyze_documents(["C:/no/existe.pdf"], "x")
    assert out.startswith("ERROR") and "No existe" in out


async def test_missing_key(app, tmp_path):
    app.settings.gemini_api_key = None
    f = tmp_path / "a.txt"
    f.write_text("x")
    assert "GEMINI_API_KEY" in await server.analyze_documents([str(f)], "x")


async def _nosleep(*_a, **_k):
    return None
