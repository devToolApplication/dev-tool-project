import subprocess
from pathlib import Path

from PIL import Image


def compose(
    scenes: list[dict],
    images: list[Image.Image],
    audio: Path | None,
    bgm: Path | None,
    size: tuple[int, int],
) -> Path:
    raise NotImplementedError
