import os
import re
import secrets
import shutil
import threading
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator
from PIL import Image, UnidentifiedImageError

from app.compose import MAX_VIDEO_BYTES, compose
from app.engine import Engine, engine_from_env

MIN_KEY_LENGTH = 24
MAX_ASSET_BYTES = MAX_VIDEO_BYTES
ID_PATTERN = r"^[A-Za-z0-9._-]{1,128}$"


def _validate_safe_id(value: str) -> str:
    if value in {".", ".."}:
        raise ValueError("Invalid id")
    return value


SafeId = Annotated[
    str,
    StringConstraints(min_length=1, max_length=128, pattern=ID_PATTERN),
    AfterValidator(_validate_safe_id),
]
ALLOWED_MEDIA_TYPES = {
    "image/png",
    "image/jpeg",
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/x-wav",
    "audio/aac",
    "audio/ogg",
    "audio/mp4",
}


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SampleSpec(RequestModel):
    id: SafeId
    prompt: str = Field(min_length=1, max_length=16_000)
    kind: Literal["person", "creature", "place", "item"] = "person"
    referenceAssetId: SafeId | None = None


class SampleJobRequest(RequestModel):
    type: Literal["SAMPLE"]
    samples: list[SampleSpec] = Field(min_length=1, max_length=200)


class SceneSpec(RequestModel):
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    prompt: str = Field(min_length=1, max_length=16_000)
    caption: str = Field(default="", max_length=10_000)
    sampleAssetIds: list[SafeId] = Field(default_factory=list, max_length=1)

    @model_validator(mode="after")
    def positive_duration(self):
        if self.end <= self.start:
            raise ValueError("Scene end must be after start")
        return self


class VideoJobRequest(RequestModel):
    type: Literal["VIDEO"]
    id: SafeId
    width: int = Field(ge=64, le=3840)
    height: int = Field(ge=64, le=3840)
    subtitles: bool
    audioAssetId: SafeId | None = None
    bgmAssetId: SafeId | None = None
    scenes: list[SceneSpec] = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def contiguous_scenes(self):
        if self.width % 2 or self.height % 2:
            raise ValueError("Video dimensions must be even")
        previous_end = 0.0
        for scene in self.scenes:
            if abs(scene.start - previous_end) > 0.001:
                raise ValueError("Scenes must form a contiguous timeline starting at zero")
            previous_end = scene.end
        return self


JobRequest = Annotated[SampleJobRequest | VideoJobRequest, Field(discriminator="type")]


@dataclass
class ContentState:
    id: str
    status: str = "queued"
    error: str | None = None
    file: Path | None = None

    def view(self) -> dict:
        return {"id": self.id, "status": self.status, "error": self.error}


@dataclass
class Job:
    id: str
    request: SampleJobRequest | VideoJobRequest
    contents: list[ContentState]
    status: str = "queued"

    def view(self) -> dict:
        return {"id": self.id, "status": self.status, "contents": [content.view() for content in self.contents]}


class Jobs:
    def __init__(self, engine: Engine, work_dir: Path, max_pending: int):
        self.engine = engine
        self.work_dir = work_dir
        self.max_pending = max_pending
        self.items: OrderedDict[str, Job] = OrderedDict()
        self.lock = threading.Lock()
        self.accepted = 0
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-worker")

    def submit(self, request: SampleJobRequest | VideoJobRequest) -> Job:
        with self.lock:
            active = sum(job.status in {"queued", "running"} for job in self.items.values())
            if active >= self.max_pending:
                raise HTTPException(429, "Queue is full")
            content_ids = [sample.id for sample in request.samples] if isinstance(request, SampleJobRequest) else [request.id]
            job = Job(uuid.uuid4().hex, request, [ContentState(content_id) for content_id in content_ids])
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

    def content(self, job_id: str, content_id: str) -> ContentState:
        job = self.get(job_id)
        content = next((item for item in job.contents if item.id == content_id), None)
        if content is None:
            raise HTTPException(404, "Content not found")
        if content.status != "done" or content.file is None:
            raise HTTPException(409, "Content is not ready")
        return content

    def shutdown(self) -> None:
        self.pool.shutdown(wait=True, cancel_futures=True)

    def _forget_old(self) -> None:
        finished = [job for job in self.items.values() if job.status in {"done", "failed"}]
        for job in finished[: max(0, len(finished) - 20)]:
            for content in job.contents:
                if content.file:
                    content.file.unlink(missing_ok=True)
            del self.items[job.id]

    def _run(self, job: Job) -> None:
        job.status = "running"
        for content in job.contents:
            content.status = "running"
        if isinstance(job.request, SampleJobRequest):
            self._run_samples(job)
        else:
            self._run_video(job)
        job.status = "done" if any(content.status == "done" for content in job.contents) else "failed"

    def _run_samples(self, job: Job) -> None:
        request = job.request
        assert isinstance(request, SampleJobRequest)
        for spec, content in zip(request.samples, job.contents, strict=True):
            try:
                prompt = spec.prompt
                dimensions = {
                    "person": (768, 1344),
                    "creature": (768, 1344),
                    "place": (1344, 768),
                    "item": (1024, 1024),
                }
                if spec.kind in {"person", "creature"}:
                    prompt += ", portrait, upper body, looking at viewer, simple background"
                else:
                    prompt += ", no humans"
                reference = None
                if spec.referenceAssetId:
                    with Image.open(self._asset_path(spec.referenceAssetId)) as source:
                        reference = source.convert("RGB")
                image = self.engine.draw(prompt, reference, *dimensions[spec.kind])
                destination = self.work_dir / "contents" / spec.id / "file"
                destination.parent.mkdir(parents=True, exist_ok=True)
                image.save(destination, format="PNG")
                content.file, content.status = destination, "done"
            except Exception:
                content.status, content.error = "failed", "SAMPLE_RENDER_FAILED"

    def _run_video(self, job: Job) -> None:
        request = job.request
        assert isinstance(request, VideoJobRequest)
        content = job.contents[0]
        try:
            images = []
            for scene in request.scenes:
                reference = None
                if scene.sampleAssetIds:
                    reference_path = self._asset_path(scene.sampleAssetIds[0])
                    with Image.open(reference_path) as source:
                        reference = source.convert("RGB")
                draw_width, draw_height = (1344, 768) if request.width >= request.height else (768, 1344)
                images.append(self.engine.draw(scene.prompt, reference, draw_width, draw_height))
            audio = self._asset_path(request.audioAssetId) if request.audioAssetId else None
            bgm = self._asset_path(request.bgmAssetId) if request.bgmAssetId else None
            output = compose(
                [scene.model_dump() for scene in request.scenes],
                images,
                audio,
                bgm,
                (request.width, request.height),
                subtitles=request.subtitles,
            )
            if output.stat().st_size > MAX_VIDEO_BYTES:
                output.unlink(missing_ok=True)
                content.status, content.error = "failed", "VIDEO_TOO_LARGE"
                return
            destination = self.work_dir / "contents" / request.id / "file"
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(output), destination)
            content.file, content.status = destination, "done"
        except ValueError as error:
            if str(error) == "VIDEO_TOO_LARGE":
                content.status, content.error = "failed", "VIDEO_TOO_LARGE"
            else:
                content.status, content.error = "failed", "VIDEO_RENDER_FAILED"
        except Exception:
            content.status, content.error = "failed", "VIDEO_RENDER_FAILED"

    def _asset_path(self, asset_id: str) -> Path:
        return self.work_dir / "assets" / asset_id


def _validate_id(value: str) -> bool:
    return bool(re.fullmatch(ID_PATTERN, value)) and value not in {".", ".."}


def create_app(engine: Engine, api_key: str, max_pending: int = 1, work_dir: Path | None = None) -> FastAPI:
    if len(api_key) < MIN_KEY_LENGTH:
        raise ValueError(f"VIDEO_API_KEY must be at least {MIN_KEY_LENGTH} characters")
    if max_pending < 1:
        raise ValueError("max_pending must be at least 1")

    root = Path(work_dir or os.environ.get("VIDEO_WORK_DIR", "/tmp/video-worker")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    jobs = Jobs(engine, root, max_pending)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        jobs.shutdown()

    def require_key(authorization: str = Header(default="")) -> None:
        expected = f"Bearer {api_key}"
        if not secrets.compare_digest(authorization.encode(), expected.encode()):
            raise HTTPException(401, "Unauthorized")

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    api = APIRouter(prefix="/v1", dependencies=[Depends(require_key)])

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/status")
    def status():
        return jobs.status()

    @api.put("/assets/{asset_id}", status_code=201)
    async def put_asset(asset_id: str, request: Request):
        if not _validate_id(asset_id):
            raise HTTPException(422, "Invalid asset id")
        media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if media_type not in ALLOWED_MEDIA_TYPES:
            raise HTTPException(415, "Unsupported asset content type")
        body = await request.body()
        if not body:
            raise HTTPException(422, "Asset is empty")
        if len(body) > MAX_ASSET_BYTES:
            raise HTTPException(413, "Asset is too large")
        destination = root / "assets" / asset_id
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(body)
        return {"id": asset_id, "size": len(body)}

    def validate_assets(request: SampleJobRequest | VideoJobRequest) -> None:
        if isinstance(request, SampleJobRequest):
            image_ids = [sample.referenceAssetId for sample in request.samples if sample.referenceAssetId]
            asset_ids = list(image_ids)
        else:
            image_ids = [scene.sampleAssetIds[0] for scene in request.scenes if scene.sampleAssetIds]
            asset_ids = list(image_ids)
            asset_ids.extend(asset_id for asset_id in (request.audioAssetId, request.bgmAssetId) if asset_id)
        for asset_id in asset_ids:
            path = root / "assets" / asset_id
            if not path.is_file():
                raise HTTPException(422, "Referenced asset does not exist")
        for asset_id in image_ids:
            try:
                with Image.open(root / "assets" / asset_id) as image:
                    image.verify()
            except (OSError, UnidentifiedImageError):
                raise HTTPException(422, "Reference asset is not a valid image") from None

    @api.post("/jobs", status_code=202)
    def create_job(request: JobRequest):
        if isinstance(request, SampleJobRequest):
            if len({sample.id for sample in request.samples}) != len(request.samples):
                raise HTTPException(422, "Duplicate sample id")
        validate_assets(request)
        return jobs.submit(request).view()

    @api.get("/jobs/{job_id}")
    def job_status(job_id: str):
        return jobs.get(job_id).view()

    @api.get("/jobs/{job_id}/contents/{content_id}/file")
    def content_file(job_id: str, content_id: str):
        content = jobs.content(job_id, content_id)
        media_type = "image/png" if isinstance(jobs.get(job_id).request, SampleJobRequest) else "video/mp4"
        return FileResponse(content.file, media_type=media_type, filename="file.png" if media_type == "image/png" else "file.mp4")

    app.include_router(api)
    return app


def app_from_env() -> FastAPI:
    api_key = os.environ.get("VIDEO_API_KEY", "")
    if len(api_key) < MIN_KEY_LENGTH:
        raise ValueError(f"VIDEO_API_KEY must be at least {MIN_KEY_LENGTH} characters")
    return create_app(
        engine_from_env(),
        api_key,
        max_pending=int(os.environ.get("VIDEO_MAX_PENDING", "1")),
        work_dir=Path(os.environ.get("VIDEO_WORK_DIR", "/tmp/video-worker")),
    )
