"""HTTP API đọc văn bản tiếng Việt thành MP3. Chạy trên máy GPU/CPU thuê, gọi qua IP công khai."""

import os
import re
import secrets
import subprocess
import tempfile
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Protocol

import numpy as np
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

MIN_KEY_LENGTH = 24
PARAGRAPH_PAUSE_SECONDS = 0.45
KEEP_FINISHED = 20
MAX_CONTENTS = 50
CONTENT_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")
GPU_CHUNK = 64


class Engine(Protocol):
    sample_rate: int

    def voices(self) -> list[str]: ...

    def synthesize_batch(self, texts: list[str], voice: Optional[str]) -> list[np.ndarray]: ...


class Item(BaseModel):
    text: str
    voice: Optional[str] = None


class ContentRequest(BaseModel):
    id: str
    items: list[Item]


class JobRequest(BaseModel):
    contents: list[ContentRequest]


@dataclass
class Content:
    id: str
    items: list[tuple[str, Optional[str]]]
    status: str = "queued"
    done: int = 0
    error: Optional[str] = None
    audio: Optional[Path] = None
    timings: list[dict[str, float]] = field(default_factory=list)

    def view(self) -> dict:
        return {"id": self.id, "status": self.status, "done": self.done, "total": len(self.items),
                "error": self.error, "timings": self.timings}

    def fail(self) -> None:
        self.status, self.error = "failed", "Synthesis failed"


@dataclass
class Job:
    id: str
    contents: list[Content]
    status: str = "queued"

    def view(self) -> dict:
        return {"id": self.id, "status": self.status, "contents": [content.view() for content in self.contents]}


Group = tuple[Optional[str], list[tuple[int, int, str]]]


def group_by_voice(contents: list[Content], chunk: int = GPU_CHUNK) -> list[Group]:
    """infer_batch chỉ nhận một giọng mỗi lần: gộp đoạn cùng giọng của mọi chương, cắt khối `chunk` đoạn."""
    voices: dict[Optional[str], list[tuple[int, int, str]]] = {}
    for content_index, content in enumerate(contents):
        for item_index, (text, voice) in enumerate(content.items):
            voices.setdefault(voice, []).append((content_index, item_index, text))
    return [(voice, rows[at : at + chunk]) for voice, rows in voices.items() for at in range(0, len(rows), chunk)]


class Jobs:
    """Một luồng đọc duy nhất; trạng thái trong bộ nhớ vì máy thuê không lưu gì cần giữ."""

    def __init__(self, engine: Engine, max_pending: int):
        self.engine, self.max_pending = engine, max_pending
        self.items: "OrderedDict[str, Job]" = OrderedDict()
        self.lock = threading.Lock()
        self.accepted = 0
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.folder = Path(tempfile.mkdtemp(prefix="tts-"))

    def submit(self, contents: list[Content]) -> Job:
        with self.lock:
            if sum(job.status in ("queued", "running") for job in self.items.values()) >= self.max_pending:
                raise HTTPException(429, "Queue is full")
            job = Job(id=uuid.uuid4().hex, contents=contents)
            self.items[job.id] = job
            self.accepted += 1
            self._forget_old()
        self.pool.submit(self._run, job)
        return job

    def get(self, job_id: str) -> Job:
        job = self.items.get(job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        return job

    def status(self) -> dict:
        with self.lock:
            states = [job.status for job in self.items.values()]
            return {"busy": "running" in states, "pending": states.count("queued"), "acceptedJobs": self.accepted}

    def _forget_old(self) -> None:
        finished = [job for job in self.items.values() if job.status in ("done", "failed")]
        for job in finished[: max(0, len(finished) - KEEP_FINISHED)]:
            for content in job.contents:
                if content.audio:
                    content.audio.unlink(missing_ok=True)
            del self.items[job.id]

    def _run(self, job: Job) -> None:
        job.status = "running"
        for content in job.contents:
            content.status = "running"
        for voice, rows in group_by_voice(job.contents):
            self._read(job, voice, [row for row in rows if job.contents[row[0]].status == "running"])
        # Chương lỗi giữa chừng còn lại file tạm: dọn để không đầy đĩa máy thuê.
        for leftover in self.folder.glob(f"{job.id}-*.pcm"):
            leftover.unlink(missing_ok=True)
        job.status = "done" if any(content.status == "done" for content in job.contents) else "failed"

    def _part(self, job: Job, content_index: int, item_index: int) -> Path:
        # Đặt tên theo số thứ tự, không theo id do bên gọi gửi.
        return self.folder / f"{job.id}-{content_index}-{item_index}.pcm"

    def _read(self, job: Job, voice: Optional[str], rows: list[tuple[int, int, str]]) -> None:
        if not rows:
            return
        try:
            audios = self.engine.synthesize_batch([text for _, _, text in rows], voice)
            for (content_index, item_index, _), audio in zip(rows, audios, strict=True):
                pcm = (np.clip(np.asarray(audio), -1, 1) * 32767).astype("<i2").tobytes()
                self._part(job, content_index, item_index).write_bytes(pcm)
                job.contents[content_index].done += 1
        except Exception as error:  # noqa: BLE001 - lỗi của model không được làm chết hàng đợi
            print(f"job {job.id} failed: {type(error).__name__}", flush=True)
            indexes = sorted({row[0] for row in rows})
            if len(indexes) > 1:
                # Đọc lại từng chương để một chương hỏng không kéo theo chương khác.
                for index in indexes:
                    self._read(job, voice, [row for row in rows if row[0] == index])
                return
            job.contents[indexes[0]].fail()
        for content_index in sorted({row[0] for row in rows}):
            content = job.contents[content_index]
            if content.status == "running" and content.done == len(content.items):
                self._encode(job, content_index)

    def _encode(self, job: Job, content_index: int) -> None:
        content = job.contents[content_index]
        try:
            rate = self.engine.sample_rate
            pause_samples = int(rate * PARAGRAPH_PAUSE_SECONDS)
            pause = bytes(pause_samples * 2)
            raw = self.folder / f"{job.id}-{content_index}.pcm"
            timings = []
            elapsed_samples = 0
            with raw.open("wb") as out:
                for item_index in range(len(content.items)):
                    part = self._part(job, content_index, item_index)
                    pcm = part.read_bytes()
                    duration_samples = len(pcm) // 2
                    timings.append({"start": elapsed_samples / rate,
                                    "end": (elapsed_samples + duration_samples) / rate})
                    elapsed_samples += duration_samples
                    out.write(pcm)
                    out.write(pause)
                    part.unlink()
                    if item_index + 1 < len(content.items):
                        elapsed_samples += pause_samples
            mp3 = raw.with_suffix(".mp3")
            command = ["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(rate), "-ac", "1"]
            subprocess.run([*command, "-i", str(raw), "-b:a", "64k", str(mp3)], check=True)
            raw.unlink()
            content.audio, content.status, content.timings = mp3, "done", timings
        except Exception as error:  # noqa: BLE001
            print(f"job {job.id} encode failed: {type(error).__name__}", flush=True)
            content.fail()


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

    @api.get("/status")
    def status():
        return jobs.status()

    @api.get("/voices")
    def voices():
        return {"voices": engine.voices()}

    def to_content(request: ContentRequest) -> Content:
        if not CONTENT_ID.fullmatch(request.id):
            raise HTTPException(422, "Invalid content id")
        if sum(len(item.text) for item in request.items) > max_chars:
            raise HTTPException(422, f"Content is longer than {max_chars} characters")
        if any(item.voice is not None and item.voice not in engine.voices() for item in request.items):
            raise HTTPException(422, "Unknown voice")
        # Đoạn chỉ có dấu câu làm model đọc ra tiếng lạ: bỏ.
        items = [(item.text.strip(), item.voice) for item in request.items if any(c.isalnum() for c in item.text)]
        if not items:
            raise HTTPException(422, "Content is empty")
        return Content(request.id, items)

    @api.post("/jobs", status_code=202)
    def create_job(request: JobRequest):
        if not 1 <= len(request.contents) <= MAX_CONTENTS:
            raise HTTPException(422, f"A job needs 1 to {MAX_CONTENTS} contents")
        if len({content.id for content in request.contents}) != len(request.contents):
            raise HTTPException(422, "Duplicate content id")
        return jobs.submit([to_content(content) for content in request.contents]).view()

    @api.get("/jobs/{job_id}")
    def job_status(job_id: str):
        return jobs.get(job_id).view()

    @api.get("/jobs/{job_id}/contents/{content_id}/audio")
    def content_audio(job_id: str, content_id: str):
        content = next((c for c in jobs.get(job_id).contents if c.id == content_id), None)
        if content is None:
            raise HTTPException(404, "Content not found")
        if content.status != "done":
            raise HTTPException(409, "Audio is not ready")
        return FileResponse(content.audio, media_type="audio/mpeg", filename=f"{content_id}.mp3")

    app.include_router(api)
    return app


def app_from_env() -> FastAPI:
    """`uvicorn app.main:app_from_env --factory`."""
    from app.engine import VieNeuEngine

    return create_app(
        VieNeuEngine(os.environ.get("TTS_VOICE", "Quỳnh Anh")),
        os.environ.get("TTS_API_KEY", ""),
    )
