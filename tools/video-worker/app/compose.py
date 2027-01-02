import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageFont

MAX_VIDEO_BYTES = 209_715_200
FPS = 25

def _font_file(font_name: str) -> Path:
    candidate = Path(font_name)
    if candidate.is_file():
        return candidate.resolve()
    if font_name == "DejaVu Sans":
        system_font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
        bundled_font = Path(ImageFont.__file__).parent / "fonts" / "DejaVuSans.ttf"
        if system_font.is_file():
            return system_font
        if bundled_font.is_file():
            return bundled_font
    font_path = subprocess.check_output(
        ["fc-match", "-f", "%{file}", font_name],
        text=True,
        timeout=5,
    ).strip()
    font_file = Path(font_path)
    if not font_file.is_file():
        raise ValueError(f"Font not found: {font_name}")
    return font_file

def _caption_chunks(caption: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in caption.split():
        pieces = [word]
        if font.getlength(word) > max_width:
            pieces = []
            piece = ""
            for character in word:
                if piece and font.getlength(piece + character) > max_width:
                    pieces.append(piece)
                    piece = character
                else:
                    piece += character
            if piece:
                pieces.append(piece)
        for piece in pieces:
            candidate = f"{current} {piece}" if current else piece
            if current and font.getlength(candidate) > max_width:
                lines.append(current)
                current = piece
            else:
                current = candidate
    if current:
        lines.append(current)
    return ["\n".join(lines[index : index + 4]) for index in range(0, len(lines), 4)]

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
    output: Path | None = None
    try:
        output_fd, output_name = tempfile.mkstemp(prefix="video-output-", suffix=".mp4")
        os.close(output_fd)
        output = Path(output_name)
        filter_parts = []
        font_size = max(1, round(height * 32 / 720))
        border = max(4, round(font_size / 4))
        side_margin = max(12, round(width * 0.025))
        max_caption_width = max(1, width - 2 * (side_margin + border))
        caption_font = None
        if subtitles and any(scene.get("caption") for scene in scenes):
            font_file = _font_file(os.environ.get("VIDEO_FONT", "DejaVu Sans"))
            shutil.copyfile(font_file, folder / "subtitle-font.ttf")
            caption_font = ImageFont.truetype(str(font_file), font_size)

        for index, (scene, image, scene_duration) in enumerate(zip(scenes, images, durations, strict=True)):
            image.convert("RGB").save(folder / f"scene-{index}.png", format="PNG")
            frames = max(1, round(scene_duration * FPS))
            part = (
                f"[{index}:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
                f"crop={width * 2}:{height * 2},"
                f"zoompan=z='min(zoom+0.0015,1.08)':x='(iw-iw/zoom)*on/max(1,{frames}-1)':"
                f"y='(ih-ih/zoom)*on/max(1,{frames}-1)':"
                f"d={frames}:s={width}x{height}:fps={FPS},trim=duration={scene_duration:.6f},"
                "setpts=PTS-STARTPTS"
            )
            caption = str(scene.get("caption", "")) if subtitles else ""
            if caption:
                assert caption_font is not None
                chunks = _caption_chunks(caption, caption_font, max_caption_width)
                chunk_duration = scene_duration / len(chunks)
                for chunk_index, chunk in enumerate(chunks):
                    caption_path = folder / f"caption-{index}-{chunk_index}.txt"
                    caption_path.write_text(chunk, encoding="utf-8")
                    start = chunk_index * chunk_duration
                    end = scene_duration if chunk_index == len(chunks) - 1 else (chunk_index + 1) * chunk_duration
                    part += (
                        f",drawtext=fontfile=subtitle-font.ttf:textfile=caption-{index}-{chunk_index}.txt:"
                        f"expansion=none:fontcolor=white:fontsize={font_size}:box=1:boxcolor=black@0.6:"
                        f"boxborderw={border}:x=(w-text_w)/2:y=h-text_h-{side_margin}:"
                        f"enable='between(t,{start:.6f},{end:.6f})'"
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
            filter_parts.append("[audio][bgm]amix=inputs=2:duration=shortest:dropout_transition=0:normalize=0[aout]")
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
                str(output),
            ]
        )
        subprocess.run(command, cwd=folder, check=True, capture_output=True, timeout=min(900, max(30, duration * 10 + 30)))
        assert output is not None
        if output.stat().st_size > MAX_VIDEO_BYTES:
            raise ValueError("VIDEO_TOO_LARGE")
        return output
    except BaseException:
        if output is not None:
            output.unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(folder, ignore_errors=True)
