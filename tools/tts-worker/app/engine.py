"""Nơi duy nhất import VieNeu."""

import os
from typing import Optional

from vieneu import Vieneu


class VieNeuEngine:
    def __init__(self, default_voice: str):
        self.model = Vieneu()
        self.sample_rate = self.model.sample_rate
        self.names = [name for _label, name in self.model.list_preset_voices()]
        if default_voice not in self.names:
            raise ValueError(f"TTS_VOICE is not a preset voice: {default_voice}")
        self.default_voice = default_voice

    def voices(self) -> list[str]:
        return self.names

    def synthesize_batch(self, texts: list[str], voice: Optional[str]):
        """Trên GPU các đoạn được đọc song song theo khối TTS_GPU_BATCH; trên CPU vẫn lần lượt."""
        return self.model.infer_batch(
            texts,
            voice=self.model.get_preset_voice(voice or self.default_voice),
            batch_size=int(os.environ.get("TTS_GPU_BATCH") or 32),
        )
