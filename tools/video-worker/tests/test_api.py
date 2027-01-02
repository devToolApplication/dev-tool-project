import io
import json
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app


API_KEY = "video-worker-test-key-1234567890"
AUTH = {"Authorization": f"Bearer {API_KEY}"}


class FakeEngine:
    def __init__(self, gate: threading.Event | None = None):
        self.calls: list[tuple[str, Image.Image | None, int, int]] = []
        self.gate = gate
        self.started = threading.Event()

    def draw(self, prompt: str, reference_image: Image.Image | None, width: int, height: int) -> Image.Image:
        self.calls.append((prompt, reference_image, width, height))
        self.started.set()
        if self.gate is not None and not self.gate.wait(timeout=3):
            raise TimeoutError("test engine gate was not released")
        return Image.new("RGB", (width, height), "darkgreen")


def png_bytes(color: str = "orange") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buffer, format="PNG")
    return buffer.getvalue()


def make_audio(path: Path, frequency: int) -> Path:
    import subprocess

    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={frequency}:sample_rate=44100",
            "-t",
            "1.5",
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    return path


def wait_for_job(client: TestClient, job_id: str, timeout: float = 15) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/v1/jobs/{job_id}", headers=AUTH)
        assert response.status_code == 200, response.text
        job = response.json()
        if job["status"] in {"done", "failed"}:
            return job
        time.sleep(0.02)
    pytest.fail(f"job {job_id} did not finish within {timeout} seconds")


def upload(client: TestClient, asset_id: str, path: Path, media_type: str) -> None:
    response = client.put(
        f"/v1/assets/{asset_id}",
        content=path.read_bytes(),
        headers={**AUTH, "Content-Type": media_type},
    )
    assert response.status_code in {200, 201}, response.text


def probe_file(path: Path) -> dict:
    import subprocess

    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    return json.loads(result.stdout)


@pytest.fixture
def api(tmp_path):
    engine = FakeEngine()
    with TestClient(create_app(engine, API_KEY, max_pending=2, work_dir=tmp_path)) as client:
        yield client, engine


def test_health_is_public_and_worker_status_uses_tts_probe_shape(api):
    client, _engine = api
    assert client.get("/health").status_code == 200
    assert client.get("/v1/status").status_code == 401
    status = client.get("/v1/status", headers=AUTH)
    assert status.status_code == 200
    assert status.json() == {"busy": False, "pending": 0, "acceptedJobs": 0}


def test_every_v1_route_rejects_missing_or_wrong_bearer_key(api):
    client, _engine = api
    protected = [
        ("get", "/v1/status", {}),
        ("put", "/v1/assets/asset-1", {"content": png_bytes()}),
        ("post", "/v1/jobs", {"json": {"type": "SAMPLE", "samples": [{"id": "sample-1", "prompt": "portrait"}]}}),
        ("get", "/v1/jobs/missing", {}),
        ("get", "/v1/jobs/missing/contents/sample-1/file", {}),
    ]
    for method, path, options in protected:
        endpoint = getattr(client, method)
        assert endpoint(path, **options).status_code == 401
        assert endpoint(path, headers={"Authorization": "Bearer wrong-key"}, **options).status_code == 401


def test_asset_ids_and_job_schema_reject_traversal_and_oversized_ids(api, tmp_path):
    client, engine = api
    base = {"type": "VIDEO", "width": 320, "height": 180, "subtitles": True}
    unsafe = {
        **base,
        "id": "video-1",
        "scenes": [{"start": 0, "end": 1, "prompt": "A scene", "caption": "Hi", "sampleAssetIds": ["../outside"]}],
    }
    too_long = {**base, "id": "x" * 129, "scenes": []}
    missing_scenes = {**base, "id": "video-2"}

    assert client.post("/v1/jobs", headers=AUTH, json=unsafe).status_code == 422
    assert client.post("/v1/jobs", headers=AUTH, json=too_long).status_code == 422
    assert client.post("/v1/jobs", headers=AUTH, json=missing_scenes).status_code == 422
    assert engine.calls == []
    assert not (tmp_path.parent / "outside").exists()


def test_video_job_renders_two_scenes_with_audio_subtitles_and_bgm(api, tmp_path):
    client, engine = api
    audio = make_audio(tmp_path / "audio.wav", 440)
    bgm = make_audio(tmp_path / "bgm.wav", 880)
    reference = tmp_path / "reference.png"
    reference.write_bytes(png_bytes())
    upload(client, "audio-1", audio, "audio/wav")
    upload(client, "bgm-1", bgm, "audio/wav")
    upload(client, "reference-1", reference, "image/png")
    payload = {
        "type": "VIDEO",
        "id": "chapter-1",
        "width": 320,
        "height": 180,
        "subtitles": True,
        "audioAssetId": "audio-1",
        "bgmAssetId": "bgm-1",
        "scenes": [
            {"start": 0, "end": 0.4, "prompt": "Scene one", "caption": "First caption", "sampleAssetIds": ["reference-1"]},
            {"start": 0.4, "end": 1, "prompt": "Scene two", "caption": "Second caption", "sampleAssetIds": []},
        ],
    }
    submitted = client.post("/v1/jobs", headers=AUTH, json=payload)
    assert submitted.status_code == 202, submitted.text
    job = wait_for_job(client, submitted.json()["id"])
    assert job["status"] == "done", job
    downloaded = client.get(f"/v1/jobs/{job['id']}/contents/chapter-1/file", headers=AUTH)
    assert downloaded.status_code == 200, downloaded.text
    output = tmp_path / "downloaded.mp4"
    output.write_bytes(downloaded.content)
    metadata = probe_file(output)
    video = next(stream for stream in metadata["streams"] if stream["codec_type"] == "video")
    assert (video["width"], video["height"]) == (320, 180)
    assert float(metadata["format"]["duration"]) == pytest.approx(1.0, abs=0.1)
    assert any(stream["codec_type"] == "audio" for stream in metadata["streams"])
    assert [call[0] for call in engine.calls] == ["Scene one", "Scene two"]
    assert isinstance(engine.calls[0][1], Image.Image)
    assert engine.calls[1][1] is None


def test_video_job_without_audio_bgm_or_subtitles_has_scene_duration(api, tmp_path):
    client, _engine = api
    payload = {
        "type": "VIDEO",
        "id": "chapter-2",
        "width": 320,
        "height": 180,
        "subtitles": False,
        "scenes": [
            {"start": 0, "end": 0.3, "prompt": "Scene one", "caption": "ignored", "sampleAssetIds": []},
            {"start": 0.3, "end": 0.6, "prompt": "Scene two", "caption": "ignored", "sampleAssetIds": []},
            {"start": 0.6, "end": 0.9, "prompt": "Scene three", "caption": "ignored", "sampleAssetIds": []},
        ],
    }
    submitted = client.post("/v1/jobs", headers=AUTH, json=payload)
    assert submitted.status_code == 202, submitted.text
    job = wait_for_job(client, submitted.json()["id"])
    assert job["status"] == "done", job
    downloaded = client.get(f"/v1/jobs/{job['id']}/contents/chapter-2/file", headers=AUTH)
    assert downloaded.status_code == 200, downloaded.text
    output = tmp_path / "silent.mp4"
    output.write_bytes(downloaded.content)
    metadata = probe_file(output)
    video = next(stream for stream in metadata["streams"] if stream["codec_type"] == "video")
    assert (video["width"], video["height"]) == (320, 180)
    assert float(metadata["format"]["duration"]) == pytest.approx(0.9, abs=0.1)
    assert not any(stream["codec_type"] == "audio" for stream in metadata["streams"])


def test_queue_rejects_second_job_and_accepts_after_first_finishes(tmp_path):
    gate = threading.Event()
    engine = FakeEngine(gate)
    with TestClient(create_app(engine, API_KEY, max_pending=1, work_dir=tmp_path)) as client:
        first = client.post(
            "/v1/jobs",
            headers=AUTH,
            json={"type": "SAMPLE", "samples": [{"id": "sample-1", "prompt": "Portrait"}]},
        )
        assert first.status_code == 202, first.text
        try:
            assert engine.started.wait(timeout=2), "first job never reached fake engine"
            second = client.post(
                "/v1/jobs",
                headers=AUTH,
                json={"type": "SAMPLE", "samples": [{"id": "sample-2", "prompt": "Portrait"}]},
            )
            assert second.status_code == 429
        finally:
            gate.set()

        assert wait_for_job(client, first.json()["id"])["status"] == "done"
        next_job = client.post(
            "/v1/jobs",
            headers=AUTH,
            json={"type": "SAMPLE", "samples": [{"id": "sample-3", "prompt": "Portrait"}]},
        )
        assert next_job.status_code == 202, next_job.text
        assert wait_for_job(client, next_job.json()["id"])["status"] == "done"
        assert len(engine.calls) == 2

@pytest.mark.parametrize(
    ("kind", "expected_size", "has_portrait", "has_no_humans"),
    [
        ("person", (768, 1344), True, False),
        ("creature", (768, 1344), True, False),
        ("place", (1344, 768), False, True),
        ("item", (1024, 1024), False, True),
    ],
)
def test_sample_kind_controls_prompt_and_canvas(api, kind, expected_size, has_portrait, has_no_humans):
    client, engine = api
    response = client.post(
        "/v1/jobs",
        headers=AUTH,
        json={"type": "SAMPLE", "samples": [{"id": f"sample-{kind}", "kind": kind, "prompt": "Scene"}]},
    )

    assert response.status_code == 202, response.text
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "done", job
    prompt, _reference, width, height = engine.calls[-1]
    assert (width, height) == expected_size
    assert ("portrait" in prompt.lower()) is has_portrait
    assert ("no humans" in prompt.lower()) is has_no_humans

def test_sample_kind_defaults_to_person(api):
    client, engine = api
    response = client.post(
        "/v1/jobs",
        headers=AUTH,
        json={"type": "SAMPLE", "samples": [{"id": "sample-default", "prompt": "Scene"}]},
    )

    assert response.status_code == 202, response.text
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "done", job
    prompt, _reference, width, height = engine.calls[-1]
    assert (width, height) == (768, 1344)
    assert "portrait" in prompt.lower()

def test_sample_job_uses_primary_asset_as_state_reference(api, tmp_path):
    client, engine = api
    primary_path = tmp_path / "primary.png"
    Image.new("RGB", (64, 64), (12, 34, 56)).save(primary_path, format="PNG")
    upload(client, "primary-file", primary_path, "image/png")
    response = client.post(
        "/v1/jobs",
        headers=AUTH,
        json={
            "type": "SAMPLE",
            "samples": [
                {
                    "id": "armor",
                    "kind": "person",
                    "prompt": "traveler wearing armor",
                    "referenceAssetId": "primary-file",
                },
            ],
        },
    )

    assert response.status_code == 202, response.text
    job = wait_for_job(client, response.json()["id"])

    assert job["status"] == "done", job
    assert [content["id"] for content in job["contents"]] == ["armor"]
    assert engine.calls[0][0].startswith("traveler wearing armor")
    assert engine.calls[0][1] is not None
    assert engine.calls[0][1].getpixel((0, 0)) == (12, 34, 56)

def test_failed_video_job_leaves_no_compose_temporary_directory(monkeypatch, tmp_path):
    import subprocess

    from app import compose as compose_module

    real_run = subprocess.run

    def failing_ffmpeg(command, *args, **kwargs):
        if command[0] == "ffmpeg":
            raise subprocess.CalledProcessError(1, command, stderr=b"render failed")
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr(compose_module.subprocess, "run", failing_ffmpeg)
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    engine = FakeEngine()
    with TestClient(create_app(engine, API_KEY, max_pending=1, work_dir=tmp_path / "work")) as client:
        response = client.post(
            "/v1/jobs",
            headers=AUTH,
            json={
                "type": "VIDEO",
                "id": "video-failed",
                "width": 320,
                "height": 180,
                "subtitles": False,
                "scenes": [{"start": 0, "end": 0.2, "prompt": "Scene"}],
            },
        )
        assert response.status_code == 202, response.text
        job = wait_for_job(client, response.json()["id"])
        assert job["status"] == "failed", job
    assert list(tmp_path.glob("video-compose-*")) == []

def test_completed_video_job_leaves_no_compose_temporary_directory(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    engine = FakeEngine()
    with TestClient(create_app(engine, API_KEY, max_pending=1, work_dir=tmp_path / "work")) as client:
        response = client.post(
            "/v1/jobs",
            headers=AUTH,
            json={
                "type": "VIDEO",
                "id": "video-done",
                "width": 320,
                "height": 180,
                "subtitles": False,
                "scenes": [{"start": 0, "end": 0.2, "prompt": "Scene"}],
            },
        )
        assert response.status_code == 202, response.text
        job = wait_for_job(client, response.json()["id"])
        assert job["status"] == "done", job
    assert list(tmp_path.glob("video-compose-*")) == []
