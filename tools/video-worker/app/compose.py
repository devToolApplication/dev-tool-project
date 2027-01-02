import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

MAX_VIDEO_BYTES = 209_715_200
FPS = 25


def compose(
    scenes: list[dict],
    images: list[Image.Image],
    audio: Path | None,
    bgm: Path | None,
    size: tuple[int, int],
    subtitles: bool = True,
) -> Path:
    if not scenes or len(scenes) != len(images):
        raise ValueError("Each scene needs one image")
    width, height = size
    if width < 1 or height < 1:
        raise ValueError("Video dimensions must be positive")
    durations = [float(scene["end"]) - float(scene["start"]) for scene in scenes]
    if any(not math.isfinite(duration) or duration <= 0 for duration in durations):
        raise ValueError("Scene durations must be positive and finite")
    duration = sum(durations)

    folder = Path(tempfile.mkdtemp(prefix="video-compose-"))
    filter_parts = []
    for index, (scene, image, scene_duration) in enumerate(zip(scenes, images, durations, strict=True)):
        image_path = folder / f"scene-{index}.png"
        image.convert("RGB").save(image_path, format="PNG")
        frames = max(1, round(scene_duration * FPS))
        part = (
            f"[{index}:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
            f"crop={width * 2}:{height * 2},"
            f"zoompan=z='min(zoom+0.0015,1.08)':x='(iw-iw/zoom)*on/max(1,{frames}-1)':"
            f"y='(ih-ih/zoom)*on/max(1,{frames}-1)':"
            f"d={frames}:s={width}x{height}:fps={FPS},trim=duration={scene_duration:.6f},"
            f"setpts=PTS-STARTPTS"
        )
        if subtitles and scene.get("caption"):
            caption_path = folder / f"caption-{index}.txt"
            caption_path.write_text(str(scene["caption"]), encoding="utf-8")
            part += (
                f",drawtext=textfile=caption-{index}.txt:expansion=none:fontcolor=white:fontsize=20:"
                "box=1:boxcolor=black@0.6:boxborderw=8:x=(w-text_w)/2:y=h-text_h-16"
            )
        filter_parts.append(part + f"[v{index}]")

    concat_inputs = "".join(f"[v{index}]" for index in range(len(scenes)))
    filter_parts.append(f"{concat_inputs}concat=n={len(scenes)}:v=1:a=0[vout]")
    inputs = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for index in range(len(scenes)):
        inputs.extend(["-i", f"scene-{index}.png"])

    audio_index = len(scenes) if audio else None
    bgm_index = len(scenes) + int(audio is not None) if bgm else None
    if audio:
        inputs.extend(["-i", str(audio)])
    if bgm:
        inputs.extend(["-stream_loop", "-1", "-i", str(bgm)])

    if audio_index is not None:
        filter_parts.append(
            f"[{audio_index}:a]aresample=44100,apad,atrim=duration={duration:.6f},asetpts=PTS-STARTPTS[audio]"
        )
    if bgm_index is not None:
        filter_parts.append(
            f"[{bgm_index}:a]atrim=duration={duration:.6f},asetpts=PTS-STARTPTS,volume=0.18[bgm]"
        )
    if audio_index is not None and bgm_index is not None:
        filter_parts.append("[audio][bgm]amix=inputs=2:duration=shortest:dropout_transition=0[aout]")
        audio_output = "[aout]"
    elif audio_index is not None:
        audio_output = "[audio]"
    elif bgm_index is not None:
        audio_output = "[bgm]"
    else:
        audio_output = None

    audio_kbps = 96 if audio_output else 0
    video_kbps = max(100, min(1100, int((MAX_VIDEO_BYTES - 1_048_576) * 8 / duration / 1000) - audio_kbps))
    command = [*inputs, "-filter_complex", ";".join(filter_parts), "-map", "[vout]"]
    if audio_output:
        command.extend(["-map", audio_output, "-c:a", "aac", "-b:a", f"{audio_kbps}k"])
    command.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-b:v",
            f"{video_kbps}k",
            "-maxrate",
            "1200k",
            "-bufsize",
            "2400k",
            "-t",
            f"{duration:.6f}",
            "-movflags",
            "+faststart",
            "output.mp4",
        ]
    )
    subprocess.run(command, cwd=folder, check=True, capture_output=True, timeout=min(900, max(30, duration * 10 + 30)))
    output = folder / "output.mp4"
    if output.stat().st_size > MAX_VIDEO_BYTES:
        output.unlink(missing_ok=True)
        raise ValueError("VIDEO_TOO_LARGE")
    return output
