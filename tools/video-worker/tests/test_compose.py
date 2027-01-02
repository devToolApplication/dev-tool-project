import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.compose import compose


def make_audio(path: Path, frequency: int, duration: float = 1.5) -> Path:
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
            str(duration),
            "-c:a",
            "pcm_s16le",
            str(path),
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    return path


def probe(path: Path) -> dict:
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


def rendered_frame(path: Path, at: float = 0.5) -> bytes:
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            str(at),
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    return result.stdout


def test_compose_uses_real_ffmpeg_with_resolution_duration_audio_bgm_and_rate_cap(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    audio = make_audio(tmp_path / "audio.wav", 440)
    bgm = make_audio(tmp_path / "bgm.wav", 880)
    scenes = [
        {"start": 0.0, "end": 0.4, "caption": "First caption"},
        {"start": 0.4, "end": 1.0, "caption": "Second caption"},
    ]
    images = [Image.new("RGB", (320, 180), "navy"), Image.new("RGB", (320, 180), "darkred")]
    real_run = subprocess.run
    commands: list[list[str]] = []

    def recording_run(command, *args, **kwargs):
        commands.append(list(command))
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr("app.compose.subprocess.run", recording_run)
    output = compose(scenes, images, audio, bgm, (320, 180))

    assert isinstance(output, Path)
    assert output.is_file()
    metadata = probe(output)
    video = next(stream for stream in metadata["streams"] if stream["codec_type"] == "video")
    assert (video["width"], video["height"]) == (320, 180)
    assert float(metadata["format"]["duration"]) == pytest.approx(1.0, abs=0.1)
    assert any(stream["codec_type"] == "audio" for stream in metadata["streams"])
    assert any("-maxrate" in command and command[command.index("-maxrate") + 1] == "1200k" for command in commands)
    assert str(audio) in commands[0]
    assert str(bgm) in commands[0]


def test_compose_burns_caption_and_omits_audio_when_not_supplied(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    image = Image.new("RGB", (320, 180), "black")
    scenes_with_caption = [{"start": 0.0, "end": 1.0, "caption": "SUBTITLE MARKER"}]
    scenes_without_caption = [{"start": 0.0, "end": 1.0, "caption": ""}]

    with_caption = compose(scenes_with_caption, [image], None, None, (320, 180))
    without_caption = compose(scenes_without_caption, [image], None, None, (320, 180))

    assert isinstance(with_caption, Path)
    assert isinstance(without_caption, Path)
    assert not any(stream["codec_type"] == "audio" for stream in probe(with_caption)["streams"])
    assert rendered_frame(with_caption) != rendered_frame(without_caption)


def test_compose_moves_a_still_image_over_time(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    image = Image.new("RGB", (320, 180), "black")
    drawing = ImageDraw.Draw(image)
    for column in range(8):
        for row in range(5):
            if (column + row) % 2 == 0:
                drawing.rectangle((column * 40, row * 40, column * 40 + 39, row * 40 + 39), fill=(220, 180, 20))

    output = compose([{"start": 0.0, "end": 1.0, "caption": ""}], [image], None, None, (320, 180))

    assert rendered_frame(output, 0.1) != rendered_frame(output, 0.8)
