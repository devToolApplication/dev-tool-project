import shutil
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

KEY = "k" * 32
AUTH = {"Authorization": f"Bearer {KEY}"}


class FakeEngine:
    sample_rate = 8000

    def __init__(self, fail_on=None, delay=0.0):
        self.fail_on, self.delay, self.spoken = fail_on, delay, []

    def voices(self):
        return ["Quỳnh Anh"]

    def synthesize(self, text, voice):
        time.sleep(self.delay)
        if self.fail_on and self.fail_on in text:
            raise RuntimeError("boom secret detail")
        self.spoken.append((text, voice))
        return np.zeros(800, dtype=np.float32)


@pytest.fixture
def engine():
    return FakeEngine()


def client(engine, **kwargs):
    return TestClient(create_app(engine, KEY, **kwargs))


def wait(api, job_id):
    for _ in range(200):
        body = api.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.02)
    raise AssertionError("job did not finish")


@pytest.mark.parametrize("key", ["", "short"])
def test_weak_or_missing_key_refuses_to_start(engine, key):
    with pytest.raises(ValueError):
        create_app(engine, key)


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": KEY}])
def test_every_v1_route_needs_the_key(engine, headers):
    api = client(engine)
    assert api.get("/v1/voices", headers=headers).status_code == 401
    assert api.post("/v1/jobs", json={"text": "a"}, headers=headers).status_code == 401
    assert api.get("/v1/jobs/x", headers=headers).status_code == 401
    assert api.get("/v1/jobs/x/audio", headers=headers).status_code == 401


def test_health_needs_no_key_and_docs_are_off(engine):
    api = client(engine)
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/docs").status_code == 404
    assert api.get("/openapi.json").status_code == 404


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_job_reads_each_paragraph_and_returns_mp3(engine):
    api = client(engine)
    created = api.post("/v1/jobs", json={"text": "Một.\n\n……\nHai.", "voice": "Quỳnh Anh"}, headers=AUTH)
    assert created.status_code == 202
    body = wait(api, created.json()["id"])
    assert (body["status"], body["done"], body["total"]) == ("done", 2, 2)
    assert engine.spoken == [("Một.", "Quỳnh Anh"), ("Hai.", "Quỳnh Anh")]
    audio = api.get(f"/v1/jobs/{created.json()['id']}/audio", headers=AUTH)
    assert audio.headers["content-type"] == "audio/mpeg"
    assert len(audio.content) > 100


def test_failed_job_reports_paragraph_without_internal_detail():
    api = client(FakeEngine(fail_on="Hai"))
    job_id = api.post("/v1/jobs", json={"text": "Một.\nHai."}, headers=AUTH).json()["id"]
    body = wait(api, job_id)
    assert body["status"] == "failed"
    assert body["error"] == "Synthesis failed at paragraph 2"
    assert api.get(f"/v1/jobs/{job_id}/audio", headers=AUTH).status_code == 409


@pytest.mark.parametrize("payload", [{"text": "  \n……"}, {"text": "x" * 101}, {"text": "a", "voice": "nobody"}, {}])
def test_bad_input_is_rejected(engine, payload):
    assert client(engine, max_chars=100).post("/v1/jobs", json=payload, headers=AUTH).status_code == 422


def test_unknown_job_is_404(engine):
    assert client(engine).get("/v1/jobs/nope", headers=AUTH).status_code == 404


def test_full_queue_is_429():
    api = client(FakeEngine(delay=0.3), max_pending=2)
    codes = [api.post("/v1/jobs", json={"text": "a"}, headers=AUTH).status_code for _ in range(3)]
    assert codes == [202, 202, 429]
