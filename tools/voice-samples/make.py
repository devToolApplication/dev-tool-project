"""Đọc mẫu mọi giọng của VieNeu thành `<giọng>.mp3`. Dùng: python make.py <thư mục ra> (cần vieneu và ffmpeg)."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from vieneu import Vieneu

TEXT = [
    "Trời vừa sập tối, căn hầm trú ẩn chỉ còn một ngọn đèn leo lét.",
    "“Đừng mở cửa,” hắn thì thầm, “ngoài kia có thứ gì đó đang đợi chúng ta.”",
]


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    model = Vieneu()
    names = [name for _label, name in model.list_preset_voices()]
    for name in names:
        target = out / f"{name}.mp3"
        if target.exists():
            continue
        audios = model.infer_batch(TEXT, voice=model.get_preset_voice(name), batch_size=2)
        with tempfile.TemporaryDirectory() as tmp:
            parts = []
            for index, audio in enumerate(audios):
                part = Path(tmp) / f"{index}.wav"
                model.save(audio, str(part))
                parts.append(part)
            listing = Path(tmp) / "parts.txt"
            listing.write_text("".join(f"file '{part}'\n" for part in parts), encoding="utf-8")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                            "-i", str(listing), "-b:a", "64k", str(target)], check=True)
        print(name, flush=True)
    (out / "voices.json").write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
