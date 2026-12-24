import base64
import os
import stat
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


class FakeModel:
    sample_rate = 48000

    def __init__(self):
        self.calls = []

    def list_preset_voices(self):
        return [("nhãn", "A"), ("nhãn", "B")]

    def get_preset_voice(self, name):
        return {"preset": name}

    def infer_batch(self, texts, voice, batch_size):
        self.calls.append((texts, voice, batch_size))
        return [[0.0]] * len(texts)


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setitem(sys.modules, "vieneu", types.SimpleNamespace(Vieneu=FakeModel))
    monkeypatch.delitem(sys.modules, "app.engine", raising=False)
    monkeypatch.delenv("TTS_GPU_BATCH", raising=False)
    from app.engine import VieNeuEngine

    yield lambda: VieNeuEngine("A")
    sys.modules.pop("app.engine", None)


@pytest.mark.parametrize("env,size", [(None, 32), ("", 32), ("8", 8)])
def test_batch_goes_to_infer_batch_with_preset_voice(engine, monkeypatch, env, size):
    if env is not None:
        monkeypatch.setenv("TTS_GPU_BATCH", env)
    subject = engine()
    assert len(subject.synthesize_batch(["x", "y"], "B")) == 2
    subject.synthesize_batch(["z"], None)
    assert subject.model.calls == [(["x", "y"], {"preset": "B"}, size), (["z"], {"preset": "A"}, size)]


def fake_bin(folder, name, body="exit 0"):
    path = folder / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def run(script, tmp_path, **env):
    return subprocess.run(
        ["sh", str(ROOT / script)],
        env={"PATH": f"{tmp_path}:{os.environ['PATH']}", **env},
        capture_output=True,
        text=True,
    )


def test_start_uses_certificate_from_environment(tmp_path):
    fake_bin(tmp_path, "uvicorn", 'echo "uvicorn $*"')
    fake_bin(tmp_path, "openssl", '[ "$1" = x509 ] || exit 9')
    certs = tmp_path / "certs"
    result = run(
        "start.sh",
        tmp_path,
        CERT_DIR=str(certs),
        TTS_CERT_PEM_B64=base64.b64encode(b"CERT").decode(),
        TTS_KEY_PEM_B64=base64.b64encode(b"KEY").decode(),
    )
    assert result.returncode == 0, result.stderr
    assert (certs / "cert.pem").read_bytes() == b"CERT"
    assert (certs / "key.pem").read_bytes() == b"KEY"
    assert stat.S_IMODE((certs / "key.pem").stat().st_mode) == 0o600
    assert "KEY" not in result.stdout


@pytest.mark.parametrize("gpu,requirements", [(True, "requirements-gpu.txt"), (False, "requirements.txt")])
def test_install_picks_requirements_then_starts(tmp_path, gpu, requirements):
    fake_bin(tmp_path, "apt-get", 'echo "apt-get $*"')
    fake_bin(tmp_path, "pip", 'echo "pip $*"')
    fake_bin(tmp_path, "uvicorn", 'echo started')
    fake_bin(tmp_path, "openssl")
    fake_bin(tmp_path, "nvidia-smi", "exit 0" if gpu else "exit 1")
    certs = tmp_path / "certs"
    certs.mkdir()
    (certs / "cert.pem").write_text("c")
    result = run("install.sh", tmp_path, CERT_DIR=str(certs))
    assert result.returncode == 0, result.stderr
    assert f"-r {requirements}" in result.stdout
    assert "ffmpeg openssl" in result.stdout
    assert result.stdout.strip().endswith("started")
