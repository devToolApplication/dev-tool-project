import json
import math
import struct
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

def audio_rms(path: Path) -> float:
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-vn",
            "-f",
            "s16le",
            "-ac",
            "1",
            "-ar",
            "44100",
            "pipe:1",
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    samples = struct.unpack(f"<{len(result.stdout) // 2}h", result.stdout)
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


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

def test_long_vietnamese_caption_wraps_inside_frame_and_changes_over_time(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    caption = "Tiếng Việt có dấu cần hiển thị đầy đủ trong phụ đề. " * 8
    real_run = subprocess.run
    caption_chunks: list[str] = []

    def recording_run(command, *args, **kwargs):
        if command[0] == "ffmpeg" and "-filter_complex" in command:
            folder = Path(kwargs["cwd"])
            caption_chunks.extend(path.read_text(encoding="utf-8") for path in sorted(folder.glob("caption-*.txt")))
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr("app.compose.subprocess.run", recording_run)
    output = compose(
        [{"start": 0.0, "end": 8.0, "caption": caption}],
        [Image.new("RGB", (640, 360), "navy")],
        None,
        None,
        (640, 360),
    )

    early = rendered_frame(output, 0.2)
    middle = rendered_frame(output, 4.0)
    late = rendered_frame(output, 7.7)
    frame_width = 640
    subtitle_rows = range(200, 360)
    for frame in (early, middle, late):
        bright_x = [
            column
            for row in subtitle_rows
            for column in range(frame_width)
            if frame[(row * frame_width + column) * 3] > 220
            and frame[(row * frame_width + column) * 3 + 1] > 220
        ]
        assert bright_x, "caption should be visible"
        assert min(bright_x) > 4
        assert max(bright_x) < frame_width - 5
    assert early != middle or middle != late, "long captions should be split across the scene"
    assert len(caption_chunks) > 1
    assert max(len(chunk.splitlines()) for chunk in caption_chunks) <= 4
    assert " ".join(" ".join(caption_chunks).split()) == " ".join(caption.split())

def test_background_music_does_not_reduce_voice_by_more_than_one_db(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    audio = make_audio(tmp_path / "voice.wav", 440)
    bgm = make_audio(tmp_path / "bgm.wav", 880)
    scene = [{"start": 0.0, "end": 1.0, "caption": ""}]
    image = Image.new("RGB", (320, 180), "black")

    voice_only = compose(scene, [image], audio, None, (320, 180))
    mixed = compose(scene, [image], audio, bgm, (320, 180))
    difference_db = 20 * math.log10(audio_rms(mixed) / audio_rms(voice_only))

    assert difference_db >= -1.0

def test_compose_removes_temporary_directories_after_success_and_failure(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    scene = [{"start": 0.0, "end": 0.2, "caption": ""}]
    image = Image.new("RGB", (320, 180), "black")
    output = compose(scene, [image], None, None, (320, 180))
    assert output.is_file()
    assert list(tmp_path.glob("video-compose-*")) == []
    output.unlink()

    real_run = subprocess.run

    def failing_ffmpeg(command, *args, **kwargs):
        if command[0] == "ffmpeg":
            raise subprocess.CalledProcessError(1, command, stderr=b"render failed")
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr("app.compose.subprocess.run", failing_ffmpeg)
    with pytest.raises(subprocess.CalledProcessError):
        compose(scene, [image], None, None, (320, 180))
    assert list(tmp_path.glob("video-compose-*")) == []
