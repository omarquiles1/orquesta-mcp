"""Registro de trabajos largos persistido en outputs/jobs.json (escritura atómica).

- Imágenes (fal.ai): siempre son trabajos; sobreviven a reinicios y se siguen consultando.
- Texto/documentos: solo se registran si superan el plazo de la herramienta. Si el servidor se
  reinicia mientras corren, quedan como FALLIDO (la tarea asyncio se pierde con el proceso).
"""

import asyncio
import json
import logging
import os
import tempfile
import time
import uuid
from collections.abc import Coroutine
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from .retry import format_error

log = logging.getLogger(__name__)

Status = Literal["EN_CURSO", "COMPLETADO", "FALLIDO"]
MAX_JOBS_KEPT = 200
MAX_FALLOS = 5


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class JobRecord(BaseModel):
    job_id: str
    kind: Literal["ask", "docs", "image"]
    provider: str
    model: str
    prompt: str
    status: Status = "EN_CURSO"
    path: str | None = None
    extra_paths: list[str] = []
    result: str | None = None
    error: str | None = None
    created_at: str
    updated_at: str
    remote: dict[str, str] | None = None  # fal: request_id, status_url, response_url
    fallos: int = 0  # consultas fallidas seguidas (imágenes); al llegar a MAX_FALLOS pasa a FALLIDO

    @property
    def done(self) -> bool:
        return self.status != "EN_CURSO"

    def elapsed(self) -> str:
        secs = (datetime.now() - datetime.fromisoformat(self.created_at)).total_seconds()
        return f"{secs:.0f} s"


class JobStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._jobs: dict[str, JobRecord] = {}
        self._tasks: dict[str, asyncio.Task[str]] = {}
        self._load()

    # ---- persistencia -------------------------------------------------------------------
    def _load(self) -> None:
        if not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for d in data:
                job = JobRecord.model_validate(d)
                if job.status == "EN_CURSO" and job.remote is None:
                    job.status, job.updated_at = "FALLIDO", now_iso()
                    job.error = "ERROR: el servidor se reinició antes de terminar. Vuelve a lanzar la petición."
                self._jobs[job.job_id] = job
        except (OSError, ValueError) as e:
            log.warning("No se pudo leer %s (%s); se empieza con un registro vacío.", self.path, e)

    def save(self) -> None:
        """Escribe en un temporal del mismo directorio y lo renombra (atómico)."""
        jobs = sorted(self._jobs.values(), key=lambda j: j.created_at)[-MAX_JOBS_KEPT:]
        payload = json.dumps([j.model_dump() for j in jobs], ensure_ascii=False, indent=1)
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".jobs-", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            for attempt in range(5):  # en Windows, un lector abierto puede bloquear el rename un instante
                try:
                    os.replace(tmp, self.path)
                    break
                except PermissionError:
                    if attempt == 4:
                        raise
                    time.sleep(0.05)
        except OSError as e:
            log.warning("No se pudo guardar %s: %s", self.path, e)

    # ---- consulta -----------------------------------------------------------------------
    def get(self, job_id: str) -> JobRecord | None:
        return self._jobs.get(job_id.strip())

    def latest(self, limit: int) -> list[JobRecord]:
        return sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)[:limit]

    # ---- alta y cierre ------------------------------------------------------------------
    def create(self, kind: Literal["ask", "docs", "image"], provider: str, model: str, prompt: str,
               remote: dict[str, str] | None = None) -> JobRecord:
        prefix = {"ask": "ask", "docs": "docs", "image": "img"}[kind]
        ts = now_iso()
        job = JobRecord(job_id=f"{prefix}-{uuid.uuid4().hex[:12]}", kind=kind, provider=provider, model=model,
                        prompt=prompt[:500], created_at=ts, updated_at=ts, remote=remote)
        self._jobs[job.job_id] = job
        self.save()
        return job

    def finish(self, job: JobRecord, *, result: str | None = None, error: str | None = None,
               path: str | None = None, extra_paths: list[str] | None = None) -> None:
        job.status = "FALLIDO" if error else "COMPLETADO"
        job.result, job.error, job.path = result, error, path
        job.extra_paths = extra_paths or []
        job.updated_at = now_iso()
        self.save()

    async def run_with_deadline(self, kind: Literal["ask", "docs"], provider: str, model: str, prompt: str,
                                coro: Coroutine[Any, Any, str], deadline: float) -> str:
        """Espera hasta `deadline` s. Si no termina, registra el trabajo y sigue en segundo plano."""
        task: asyncio.Task[str] = asyncio.create_task(coro)
        await asyncio.wait({task}, timeout=deadline)
        if task.done():
            return task.result()  # si lanzó, la excepción la recoge el llamador

        job = self.create(kind, provider, model, prompt)
        self._tasks[job.job_id] = task

        def settle(t: asyncio.Task[str]) -> None:
            self._tasks.pop(job.job_id, None)
            if t.cancelled():
                self.finish(job, error="ERROR: trabajo cancelado.")
            elif (exc := t.exception()) is not None:
                self.finish(job, error=format_error(exc))
            else:
                self.finish(job, result=t.result())

        task.add_done_callback(settle)
        return (f"PENDIENTE job_id={job.job_id}\n"
                f"Tarda más de {deadline:.0f} s y sigue en segundo plano. Consulta con job_status('{job.job_id}').")
