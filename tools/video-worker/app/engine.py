import os
from typing import Protocol

from PIL import Image


class Engine(Protocol):
    def draw(self, prompt: str, reference_image: Image.Image | None, width: int, height: int) -> Image.Image: ...


class _AnimagineEngine:
    def __init__(self, pipeline, style: str = "ancient chinese fantasy"):
        self.pipeline = pipeline
        self.style = style

    def draw(self, prompt: str, reference_image: Image.Image | None, width: int, height: int) -> Image.Image:
        self.pipeline.set_ip_adapter_scale(0.25 if reference_image is not None else 0.0)
        quality = f", masterpiece, best quality, very aesthetic, anime illustration, {self.style}"
        negative = "lowres, bad anatomy, bad hands, extra digits, text, watermark, signature, worst quality, low quality, blurry, nsfw"
        adapter_image = reference_image if reference_image is not None else Image.new("RGB", (512, 512), "gray")
        result = self.pipeline(
            prompt=prompt + quality,
            negative_prompt=negative,
            ip_adapter_image=adapter_image,
            width=width,
            height=height,
            num_inference_steps=26,
            guidance_scale=6,
        )
        return result.images[0]


def engine_from_env() -> Engine:
    import torch
    from diffusers import StableDiffusionXLPipeline
    from transformers import CLIPVisionModelWithProjection

    image_encoder = CLIPVisionModelWithProjection.from_pretrained(
        "h94/IP-Adapter",
        subfolder="models/image_encoder",
        torch_dtype=torch.float16,
    )
    pipeline = StableDiffusionXLPipeline.from_pretrained(
        "cagliostrolab/animagine-xl-3.1",
        image_encoder=image_encoder,
        torch_dtype=torch.float16,
        use_safetensors=True,
    )
    pipeline.load_ip_adapter(
        "h94/IP-Adapter",
        subfolder="sdxl_models",
        weight_name="ip-adapter-plus_sdxl_vit-h.safetensors",
    )
    pipeline.enable_model_cpu_offload()
    return _AnimagineEngine(pipeline, os.environ.get("VIDEO_STYLE", "ancient chinese fantasy"))
