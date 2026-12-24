"""Nơi duy nhất import VieNeu."""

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

    def synthesize(self, text: str, voice: Optional[str]):
        return self.model.infer(text, voice=self.model.get_preset_voice(voice or self.default_voice))
