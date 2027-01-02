import shutil
import subprocess
import threading
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import Content, create_app, group_by_voice

KEY = "k" * 32
AUTH = {"Authorization": f"Bearer {KEY}"}
pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


class FakeEngine:
    sample_rate = 8000

    def __init__(self, fail_on=None, delay=0.0, gate=None):
        self.fail_on, self.delay, self.gate, self.calls = fail_on, delay, gate, []

    def voices(self):
        return ["A", "B"]

    def synthesize_batch(self, texts, voice):
        time.sleep(self.delay)
        if self.gate:
            self.gate.wait(5)
        if self.fail_on and any(self.fail_on in text for text in texts):
            raise RuntimeError("boom secret detail")
        self.calls.append((voice, list(texts)))
        # Biên độ theo số trong text để kiểm được thứ tự trong file ghép.
        return [np.full(800, amplitude(text), dtype=np.float32) for text in texts]


def amplitude(text):
    digits = "".join(char for char in text if char.isdigit())
    return int(digits or 1) / 10


def content(content_id, *items):
    return {"id": content_id, "items": [{"text": text, "voice": voice} for text, voice in items]}


def payload(*contents):
    return {"contents": list(contents)}


ONE = payload(content("c1", ("Một.", "A")))


@pytest.fixture
def engine():
    return FakeEngine()


def client(engine, **kwargs):
    return TestClient(create_app(engine, KEY, **kwargs))


def post(api, body):
    return api.post("/v1/jobs", json=body, headers=AUTH)


def wait(api, job_id):
    for _ in range(500):
        body = api.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def mp3(api, job_id, content_id):
    return api.get(f"/v1/jobs/{job_id}/contents/{content_id}/audio", headers=AUTH)


def pcm(data):
    command = ["ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-f", "s16le", "-ar", "8000", "-ac", "1", "pipe:1"]
    return np.frombuffer(subprocess.run(command, input=data, capture_output=True, check=True).stdout, dtype="<i2")


@pytest.mark.parametrize("key", ["", "short"])
def test_weak_or_missing_key_refuses_to_start(engine, key):
    with pytest.raises(ValueError):
        create_app(engine, key)


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": KEY}])
def test_every_v1_route_needs_the_key(engine, headers):
    api = client(engine)
    assert api.get("/v1/voices", headers=headers).status_code == 401
    assert api.post("/v1/jobs", json=ONE, headers=headers).status_code == 401
    assert api.get("/v1/jobs/x", headers=headers).status_code == 401
    assert api.get("/v1/jobs/x/contents/c/audio", headers=headers).status_code == 401


def test_health_needs_no_key_and_docs_are_off(engine):
    api = client(engine)
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/docs").status_code == 404
    assert api.get("/openapi.json").status_code == 404


def test_batch_returns_one_mp3_per_content(engine):
    api = client(engine)
    created = post(api, payload(content("c1", ("1", "A"), ("……", "A"), ("2", "A")), content("c2", ("9", "A"))))
    assert created.status_code == 202
    job_id = created.json()["id"]
    body = wait(api, job_id)
    assert body["status"] == "done"
    assert body["contents"] == [
        {"id": "c1", "status": "done", "done": 2, "total": 2, "error": None,
         "timings": [{"start": 0, "end": 0.1}, {"start": 0.55, "end": 0.65}]},
        {"id": "c2", "status": "done", "done": 1, "total": 1, "error": None,
         "timings": [{"start": 0, "end": 0.1}]},
    ]
    first, second = mp3(api, job_id, "c1"), mp3(api, job_id, "c2")
    assert first.headers["content-type"] == "audio/mpeg"
    assert len(first.content) > 100 and first.content != second.content
    assert mp3(api, job_id, "nope").status_code == 404


def test_engine_called_per_voice_across_contents(engine):
    api = client(engine)
    body = payload(content("c1", ("1", "A"), ("2", "B")), content("c2", ("3", "A"), ("4", "B")))
    wait(api, post(api, body).json()["id"])
    assert engine.calls == [("A", ["1", "3"]), ("B", ["2", "4"])]


def test_group_by_voice_splits_large_groups():
    contents = [["c1", [("1", "A"), ("2", "A"), ("3", "A")]]]
    groups = group_by_voice([Content(content_id, items) for content_id, items in contents], chunk=2)
    assert groups == [("A", [(0, 0, "1"), (0, 1, "2")]), ("A", [(0, 2, "3")])]


def test_audio_keeps_item_order(engine):
    api = client(engine)
    job_id = post(api, payload(content("c1", ("8", "A"), ("2", "B"), ("5", "A")))).json()["id"]
    wait(api, job_id)
    samples = np.abs(pcm(mp3(api, job_id, "c1").content).astype(int))
    # Ba đoạn 0,1 s, cách nhau 0,45 s nghỉ: đo ở giữa mỗi đoạn.
    levels = [samples[int(8000 * at) : int(8000 * at) + 400].mean() for at in (0.025, 0.575, 1.125)]
    assert levels[0] > levels[2] > levels[1]


def test_timings_follow_items_and_pause():
    class TimedEngine(FakeEngine):
        lengths = {"one": 8000, "two": 16000, "three": 4000}

        def synthesize_batch(self, texts, voice):
            return [np.zeros(self.lengths[text], dtype=np.float32) for text in texts]

    api = client(TimedEngine())
    job_id = post(api, payload(content("c1", ("one", "A"), ("two", "A"), ("three", "A")))).json()["id"]
    body = wait(api, job_id)

    assert body["contents"][0]["timings"] == [
        {"start": 0, "end": 1},
        {"start": 1.45, "end": 3.45},
        {"start": 3.9, "end": 4.4},
    ]


def test_failed_voice_call_fails_only_its_contents():
    api = client(FakeEngine(fail_on="2"))
    job_id = post(api, payload(content("c1", ("1", "A")), content("c2", ("2", "B")))).json()["id"]
    body = wait(api, job_id)
    assert body["status"] == "done"
    assert [c["status"] for c in body["contents"]] == ["done", "failed"]
    assert body["contents"][1]["error"] == "Synthesis failed"
    assert "secret" not in str(body)
    assert mp3(api, job_id, "c1").status_code == 200
    assert mp3(api, job_id, "c2").status_code == 409


def test_bad_chapter_does_not_fail_others_read_in_the_same_batch():
    api = client(FakeEngine(fail_on="2"))
    body = payload(content("c1", ("1", "A"), ("3", "A")), content("c2", ("2", "A")), content("c3", ("4", "A")))
    job_id = post(api, body).json()["id"]
    assert [c["status"] for c in wait(api, job_id)["contents"]] == ["done", "failed", "done"]
    assert [c["done"] for c in wait(api, job_id)["contents"]] == [2, 0, 1]


def test_job_fails_when_every_content_fails():
    api = client(FakeEngine(fail_on="Một"))
    assert wait(api, post(api, ONE).json()["id"])["status"] == "failed"


@pytest.mark.parametrize(
    "body",
    [
        {},
        payload(),
        payload(*[content(f"c{i}", ("a", "A")) for i in range(51)]),
        payload(content("c1", ("a", "A")), content("c1", ("b", "A"))),
        payload(content("a/b", ("a", "A"))),
        payload(content("c1")),
        payload(content("c1", ("……", "A"))),
        payload(content("c1", ("a", "nobody"))),
        payload(content("c1", ("x" * 60, "A"), ("y" * 41, "A"))),
        {"text": "a"},
    ],
)
def test_rejects(engine, body):
    assert post(client(engine, max_chars=100), body).status_code == 422


def test_unknown_job_is_404(engine):
    assert client(engine).get("/v1/jobs/nope", headers=AUTH).status_code == 404


def test_full_queue_is_429():
    api = client(FakeEngine(delay=0.3), max_pending=2)
    assert [post(api, ONE).status_code for _ in range(3)] == [202, 202, 429]


def test_status_reports_busy_pending_and_accepted_jobs():
    gate = threading.Event()
    api = client(FakeEngine(gate=gate))
    status = lambda: api.get("/v1/status", headers=AUTH).json()
    assert api.get("/v1/status").status_code == 401
    assert status() == {"busy": False, "pending": 0, "acceptedJobs": 0}
    job_id = post(api, ONE).json()["id"]
    for _ in range(200):
        if status()["busy"]:
            break
        time.sleep(0.01)
    assert status() == {"busy": True, "pending": 0, "acceptedJobs": 1}
    second = post(api, ONE).json()["id"]
    assert status() == {"busy": True, "pending": 1, "acceptedJobs": 2}
    gate.set()
    wait(api, job_id), wait(api, second)
    assert status() == {"busy": False, "pending": 0, "acceptedJobs": 2}


@pytest.mark.parametrize("broken", ["second voice", "ffmpeg"])
def test_failed_content_leaves_no_pcm_files(monkeypatch, tmp_path, broken):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    if broken == "ffmpeg":

        def fail(*args, **kwargs):
            raise OSError("no ffmpeg")

        monkeypatch.setattr("app.main.subprocess.run", fail)
    api = client(FakeEngine(fail_on="2" if broken == "second voice" else None))
    job_id = post(api, payload(content("c1", ("1", "A"), ("2", "B")))).json()["id"]
    assert wait(api, job_id)["status"] == "failed"
    assert list(tmp_path.rglob("*.pcm")) == []
