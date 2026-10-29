from pathlib import Path

import httpx
import respx

from megacerebro_mcp import server
from megacerebro_mcp.jobs import JobStore

BASE = "https://queue.fal.run/fal-ai/flux"
SUBMIT = "https://queue.fal.run/fal-ai/flux/schnell"
STATUS = f"{BASE}/requests/r1/status"
RESULT = f"{BASE}/requests/r1"
IMG = "https://v3.fal.media/files/abc/out.png"


def submit_ok():
    return httpx.Response(
        200, json={"request_id": "r1", "status_url": STATUS, "response_url": RESULT, "queue_position": 0}
    )


@respx.mock
async def test_submit_poll_download(app):
    sub = respx.post(SUBMIT).mock(return_value=submit_ok())
    respx.get(STATUS).mock(
        side_effect=[
            httpx.Response(202, json={"status": "IN_QUEUE", "queue_position": 3}),
            httpx.Response(200, json={"status": "COMPLETED"}),
        ]
    )
    respx.get(RESULT).mock(return_value=httpx.Response(200, json={"images": [{"url": IMG, "content_type": "image/png"}]}))
    img = respx.get(IMG).mock(return_value=httpx.Response(200, content=b"\x89PNG fake"))

    out = await server.image_submit("un gato")
    assert out.startswith("job_id=img-")
    job_id = out.split("job_id=")[1].split()[0]
    assert sub.calls.last.request.headers["authorization"] == "Key fal-test"

    first = await server.job_status(job_id)
    assert first.startswith("EN_CURSO") and "posición en cola 3" in first

    done = await server.job_status(job_id)
    assert done.startswith("COMPLETADO")
    path = Path(done.split("ruta: ")[1].strip())
    assert path.parent == app.settings.outputs_dir.resolve() and path.read_bytes() == b"\x89PNG fake"
    assert "authorization" not in img.calls.last.request.headers  # la clave no va al CDN
    assert "base64" not in done

    # Persistido: un servidor nuevo recuerda el trabajo terminado.
    again = JobStore(app.settings.outputs_dir / ".jobs.json").get(job_id)
    assert again is not None and again.paths == [str(path)]


@respx.mock
async def test_fal_failure_reported(app):
    respx.post(SUBMIT).mock(return_value=submit_ok())
    respx.get(STATUS).mock(return_value=httpx.Response(200, json={"status": "COMPLETED", "error": "NSFW", "error_type": "x"}))
    job_id = (await server.image_submit("x")).split("job_id=")[1].split()[0]
    assert (await server.job_status(job_id)).startswith("FALLIDO")


async def test_invalid_model(app):
    out = await server.image_submit("x", model="../../etc")
    assert out.startswith("ERROR")


@respx.mock
async def test_submit_401(app):
    respx.post(SUBMIT).mock(return_value=httpx.Response(401, json={"detail": "bad key"}))
    out = await server.image_submit("x")
    assert out.startswith("ERROR") and "401" in out
