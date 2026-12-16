import json
import re
from pathlib import Path

import httpx
import respx

from megacerebro_mcp import server
from megacerebro_mcp.images import slugify

BASE = "https://queue.fal.run/fal-ai/flux"
SUBMIT = "https://queue.fal.run/fal-ai/flux/schnell"
STATUS = f"{BASE}/requests/r1/status"
RESULT = f"{BASE}/requests/r1"
IMG = "https://v3.fal.media/files/abc/out.png"


def submit_ok() -> httpx.Response:
    return httpx.Response(200, json={"request_id": "r1", "status_url": STATUS, "response_url": RESULT,
                                     "queue_position": 0})


def mock_completion() -> respx.Route:
    images = {"images": [{"url": IMG, "content_type": "image/png"}]}
    respx.get(RESULT).mock(return_value=httpx.Response(200, json=images))
    return respx.get(IMG).mock(return_value=httpx.Response(200, content=b"\x89PNG fake"))


def job_id_of(out: str) -> str:
    return out.split("job_id=")[1].split()[0]


@respx.mock
async def test_submit_poll_download(app):
    sub = respx.post(SUBMIT).mock(return_value=submit_ok())
    polls = respx.get(STATUS).mock(side_effect=[
        httpx.Response(202, json={"status": "IN_QUEUE", "queue_position": 3}),
        httpx.Response(200, json={"status": "COMPLETED"}),
    ])
    img = mock_completion()

    out = await server.image_submit("Un gato naranja, estilo acuarela")
    assert out.startswith("job_id=img-")
    job_id = job_id_of(out)
    assert sub.calls.last.request.headers["authorization"] == "Key fal-test"

    first = await server.job_status(job_id)
    assert first.startswith("EN_CURSO") and "posición en cola 3" in first

    done = await server.job_status(job_id)
    assert done.startswith("COMPLETADO")
    path = Path(done.split("ruta: ")[1].strip())
    assert path.parent == (app.settings.outputs_dir / "images").resolve()
    assert re.fullmatch(r"\d{8}-\d{6}_un-gato-naranja-estilo-acuarela\.png", path.name)
    assert path.read_bytes() == b"\x89PNG fake"
    assert "authorization" not in img.calls.last.request.headers  # la clave no viaja al CDN
    assert "base64" not in done
    assert sub.call_count == 1 and polls.call_count == 2

    rec = json.loads((app.settings.outputs_dir / "jobs.json").read_text(encoding="utf-8"))[0]
    for k in ("job_id", "provider", "model", "prompt", "status", "path", "created_at"):
        assert k in rec
    assert rec["status"] == "COMPLETADO" and rec["path"] == str(path) and rec["provider"] == "fal"


@respx.mock
async def test_jobs_survive_restart(app, make_app):
    respx.post(SUBMIT).mock(return_value=submit_ok())
    job_id = job_id_of(await server.image_submit("x"))

    # "Reinicio": App y JobStore nuevos leyendo el mismo outputs/jobs.json.
    app2 = make_app()
    assert app2 is not app and app2.jobs.get(job_id) is not None
    respx.get(STATUS).mock(return_value=httpx.Response(200, json={"status": "COMPLETED"}))
    mock_completion()
    done = await server.job_status(job_id)
    assert done.startswith("COMPLETADO") and "ruta: " in done

    app3 = make_app()
    assert (await server.job_status(job_id)) == done
    assert job_id in await server.list_jobs()
    assert app3.jobs.get(job_id).status == "COMPLETADO"


async def test_pending_text_job_marked_failed_after_restart(app, make_app):
    job = app.jobs.create("ask", "deepseek", "deepseek-v4-pro", "prompt largo")
    make_app()
    out = await server.job_status(job.job_id)
    assert out.startswith("FALLIDO") and "reinició" in out


def test_atomic_write_leaves_no_temp_files(app):
    for i in range(5):
        app.jobs.create("image", "fal", "m", f"p{i}", remote={"request_id": str(i), "status_url": "s",
                                                              "response_url": "r"})
    files = sorted(p.name for p in app.settings.outputs_dir.iterdir())
    assert files == ["jobs.json"]
    assert len(json.loads((app.settings.outputs_dir / "jobs.json").read_text(encoding="utf-8"))) == 5


@respx.mock
async def test_list_jobs_newest_first(app):
    respx.post(SUBMIT).mock(return_value=submit_ok())
    a = job_id_of(await server.image_submit("primero"))
    b = job_id_of(await server.image_submit("segundo"))
    app.jobs.get(b).created_at = "2099-01-01T00:00:00"
    lines = (await server.list_jobs(limit=10)).splitlines()
    assert lines[0].startswith(b) and lines[1].startswith(a)
    assert len((await server.list_jobs(limit=1)).splitlines()) == 1


async def test_list_jobs_empty(app):
    assert await server.list_jobs() == "No hay trabajos registrados."


@respx.mock
async def test_fal_failure_reported(app):
    respx.post(SUBMIT).mock(return_value=submit_ok())
    respx.get(STATUS).mock(return_value=httpx.Response(200, json={"status": "COMPLETED", "error": "NSFW",
                                                                  "error_type": "content"}))
    out = await server.job_status(job_id_of(await server.image_submit("x")))
    assert out.startswith("FALLIDO") and "NSFW" in out


@respx.mock
async def test_session_budget(app):
    app.cfg.images.max_images_per_session = 1
    respx.post(SUBMIT).mock(return_value=submit_ok())
    assert (await server.image_submit("uno")).startswith("job_id=")
    out = await server.image_submit("dos")
    assert out.startswith("ERROR: Presupuesto de imágenes de esta sesión agotado (1)")


@respx.mock
async def test_missing_key(app):
    app.settings.fal_key = None
    submit = respx.post(SUBMIT).mock(return_value=submit_ok())
    out = await server.image_submit("x")
    assert out == "ERROR: Falta FAL_KEY en .env (imágenes). Añádela y reinicia el servidor (/mcp)."
    assert submit.call_count == 0


@respx.mock
async def test_401_not_retried(app):
    route = respx.post(SUBMIT).mock(return_value=httpx.Response(401, json={"detail": "bad key"}))
    out = await server.image_submit("x")
    assert out.startswith("ERROR: 401 en fal") and "FAL_KEY" in out
    assert route.call_count == 1


@respx.mock
async def test_429_retried_then_ok(app):
    route = respx.post(SUBMIT).mock(side_effect=[httpx.Response(429, json={}), submit_ok()])
    assert (await server.image_submit("x")).startswith("job_id=")
    assert route.call_count == 2


@respx.mock
async def test_timeout(app):
    route = respx.post(SUBMIT).mock(side_effect=httpx.ReadTimeout("slow"))
    out = await server.image_submit("x")
    assert out.startswith("ERROR: Timeout en fal (10 s) tras 3 reintentos")
    assert route.call_count == 4


async def test_invalid_model(app):
    assert (await server.image_submit("x", model="../../etc")).startswith("ERROR: Modelo de fal.ai no válido")


def test_slugify():
    assert slugify("¡Árbol en la niebla! 4K") == "arbol-en-la-niebla-4k"
    assert slugify("???") == "imagen"
