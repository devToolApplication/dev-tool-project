"""HTTP API đọc văn bản tiếng Việt thành MP3. Chạy trên máy GPU/CPU thuê, gọi qua IP công khai."""

import os
import secrets
import subprocess
import tempfile
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Protocol

import numpy as np
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

MIN_KEY_LENGTH = 24
PARAGRAPH_PAUSE_SECONDS = 0.45
KEEP_FINISHED = 20


class Engine(Protocol):
    sample_rate: int

    def voices(self) -> list[str]: ...

    def synthesize(self, text: str, voice: Optional[str]) -> np.ndarray: ...


@dataclass
class Job:
    id: str
    total: int
    status: str = "queued"
    done: int = 0
    error: Optional[str] = None
    audio: Optional[Path] = None

    def view(self) -> dict:
        return {"id": self.id, "status": self.status, "done": self.done, "total": self.total, "error": self.error}


class JobRequest(BaseModel):
    text: str
    voice: Optional[str] = None


def paragraphs(text: str) -> list[str]:
    """Mỗi dòng một đoạn; bỏ dòng chỉ có dấu câu."""
    return [line.strip() for line in text.splitlines() if any(char.isalnum() for char in line)]


class Jobs:
    """Một luồng đọc duy nhất; trạng thái trong bộ nhớ vì máy thuê không lưu gì cần giữ."""

    def __init__(self, engine: Engine, max_pending: int):
        self.engine, self.max_pending = engine, max_pending
        self.items: "OrderedDict[str, Job]" = OrderedDict()
        self.lock = threading.Lock()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.folder = Path(tempfile.mkdtemp(prefix="tts-"))

    def submit(self, lines: list[str], voice: Optional[str]) -> Job:
        with self.lock:
            if sum(job.status in ("queued", "running") for job in self.items.values()) >= self.max_pending:
                raise HTTPException(429, "Queue is full")
            job = Job(id=uuid.uuid4().hex, total=len(lines))
            self.items[job.id] = job
            self._forget_old()
        self.pool.submit(self._run, job, lines, voice)
        return job

    def get(self, job_id: str) -> Job:
        job = self.items.get(job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        return job

    def _forget_old(self) -> None:
        finished = [job for job in self.items.values() if job.status in ("done", "failed")]
        for job in finished[: max(0, len(finished) - KEEP_FINISHED)]:
            if job.audio:
                job.audio.unlink(missing_ok=True)
            del self.items[job.id]

    def _run(self, job: Job, lines: list[str], voice: Optional[str]) -> None:
        job.status = "running"
        try:
            rate = self.engine.sample_rate
            pause = bytes(int(rate * PARAGRAPH_PAUSE_SECONDS) * 2)
            raw = self.folder / f"{job.id}.pcm"
            with raw.open("wb") as out:
                for line in lines:
                    audio = np.asarray(self.engine.synthesize(line, voice))
                    out.write((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
                    out.write(pause)
                    job.done += 1
            mp3 = raw.with_suffix(".mp3")
            command = ["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(rate), "-ac", "1"]
            subprocess.run([*command, "-i", str(raw), "-b:a", "64k", str(mp3)], check=True)
            raw.unlink()
            job.audio, job.status = mp3, "done"
        except Exception as error:  # noqa: BLE001 - lỗi của model không được làm chết hàng đợi
            print(f"job {job.id} failed: {type(error).__name__}", flush=True)
            job.status, job.error = "failed", f"Synthesis failed at paragraph {min(job.done + 1, job.total)}"


def create_app(engine: Engine, api_key: str, max_chars: int = 100_000, max_pending: int = 5) -> FastAPI:
    if len(api_key) < MIN_KEY_LENGTH:
        raise ValueError(f"TTS_API_KEY must be at least {MIN_KEY_LENGTH} characters")

    def require_key(authorization: str = Header(default="")) -> None:
        if not secrets.compare_digest(authorization.encode(), f"Bearer {api_key}".encode()):
            raise HTTPException(401, "Unauthorized")

    jobs = Jobs(engine, max_pending)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    api = APIRouter(prefix="/v1", dependencies=[Depends(require_key)])

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/voices")
    def voices():
        return {"voices": engine.voices()}

    @api.post("/jobs", status_code=202)
    def create_job(request: JobRequest):
        lines = paragraphs(request.text)
        if not lines:
            raise HTTPException(422, "Text is empty")
        if len(request.text) > max_chars:
            raise HTTPException(422, f"Text is longer than {max_chars} characters")
        if request.voice is not None and request.voice not in engine.voices():
            raise HTTPException(422, "Unknown voice")
        return jobs.submit(lines, request.voice).view()

    @api.get("/jobs/{job_id}")
    def job_status(job_id: str):
        return jobs.get(job_id).view()

    @api.get("/jobs/{job_id}/audio")
    def job_audio(job_id: str):
        job = jobs.get(job_id)
        if job.status != "done":
            raise HTTPException(409, "Audio is not ready")
        return FileResponse(job.audio, media_type="audio/mpeg", filename=f"{job_id}.mp3")

    app.include_router(api)
    return app


def app_from_env() -> FastAPI:
    """`uvicorn app.main:app_from_env --factory`."""
    from app.engine import VieNeuEngine

    return create_app(
        VieNeuEngine(os.environ.get("TTS_VOICE", "Quỳnh Anh")),
        os.environ.get("TTS_API_KEY", ""),
    )
