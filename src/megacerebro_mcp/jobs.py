"""Registro de trabajos: tareas locales en segundo plano y trabajos de la cola de fal.ai.

Los trabajos de fal se guardan en outputs/.jobs.json para sobrevivir a un reinicio del
servidor; las tareas locales (texto) viven solo en memoria.
"""

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Coroutine
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .retry import format_error

log = logging.getLogger(__name__)


@dataclass
class Job:
    id: str
    kind: str
    created: float = field(default_factory=time.time)
    task: asyncio.Task | None = None
    remote: dict | None = None  # fal: model, request_id, status_url, response_url
    result: str | None = None
    error: str | None = None
    paths: list[str] = field(default_factory=list)

    @property
    def done(self) -> bool:
        return self.result is not None or self.error is not None

    def elapsed(self) -> str:
        return f"{time.time() - self.created:.0f}s"


class JobStore:
    def __init__(self, persist_file: Path | None = None):
        self._jobs: dict[str, Job] = {}
        self._persist = persist_file
        self._load()

    def _load(self) -> None:
        if not self._persist or not self._persist.is_file():
            return
        try:
            for d in json.loads(self._persist.read_text(encoding="utf-8")):
                self._jobs[d["id"]] = Job(**d)
        except (OSError, ValueError, TypeError, KeyError) as e:
            log.warning("No se pudo leer %s: %s", self._persist, e)

    def _save(self) -> None:
        if not self._persist:
            return
        data = [
            {k: getattr(j, k) for k in ("id", "kind", "created", "remote", "result", "error", "paths")}
            for j in self._jobs.values()
            if j.remote is not None
        ]
        try:
            self._persist.parent.mkdir(parents=True, exist_ok=True)
            self._persist.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as e:
            log.warning("No se pudo guardar %s: %s", self._persist, e)

    @staticmethod
    def new_id(kind: str) -> str:
        return f"{kind}-{uuid.uuid4().hex[:12]}"

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id.strip())

    def add_remote(self, kind: str, remote: dict) -> Job:
        job = Job(id=self.new_id(kind), kind=kind, remote=remote)
        self._jobs[job.id] = job
        self._save()
        return job

    def update(self, job: Job) -> None:
        if job.remote is not None:
            self._save()

    @staticmethod
    def _settle(job: Job) -> None:
        t = job.task
        if t is None or not t.done() or job.done:
            return
        if t.cancelled():
            job.error = "ERROR [cancelado]"
        elif t.exception() is not None:
            job.error = format_error(t.exception())
            log.warning("Trabajo %s falló: %s", job.id, job.error)
        else:
            job.result = t.result()

    def spawn(self, kind: str, coro: Coroutine[Any, Any, str]) -> Job:
        job = Job(id=self.new_id(kind), kind=kind)
        job.task = asyncio.create_task(coro, name=job.id)
        job.task.add_done_callback(lambda _t: self._settle(job))
        self._jobs[job.id] = job
        return job

    async def run_with_deadline(self, kind: str, coro: Coroutine[Any, Any, str], deadline: float) -> str:
        """Espera hasta `deadline` s; si no termina, el trabajo sigue en segundo plano."""
        job = self.spawn(kind, coro)
        await asyncio.wait({job.task}, timeout=deadline)
        self._settle(job)
        if job.done:
            self._jobs.pop(job.id, None)
            return job.result if job.result is not None else job.error
        return (
            f"PENDIENTE job_id={job.id}\n"
            f"La tarea supera {deadline:.0f}s y sigue en segundo plano. Consulta con job_status('{job.id}')."
        )
