from typing import Protocol

from PIL import Image


class Engine(Protocol):
    def draw(self, prompt: str, reference_image: Image.Image | None, width: int, height: int) -> Image.Image: ...


def engine_from_env() -> Engine:
    raise NotImplementedError
