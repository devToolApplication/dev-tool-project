"""Chạy một vai của feature-flow bằng Codex. Chạy từ gốc repo.

    echo "<việc được giao>" | run_codex.py <vai> [--dry-run]

Model và effort lấy từ models.json; để trống thì dùng mặc định trong cấu hình Codex của máy.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


def build(role, settings, codex):
    command = [codex, "exec", "--sandbox", "workspace-write"]
    if settings.get("model"):
        command += ["--model", settings["model"]]
    if settings.get("effort"):
        command += ["-c", f"model_reasoning_effort={settings['effort']}"]
    if settings.get("network"):
        command += ["-c", "sandbox_workspace_write.network_access=true"]
    return command + ["-"]


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    models = json.loads((SKILL / "models.json").read_text(encoding="utf-8-sig"))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("role", choices=sorted(models))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    settings = models[args.role]
    if settings["runner"] != "codex":
        print(f"{args.role} được cấu hình chạy bằng {settings['runner']}, không phải codex")
        return 2
    codex = shutil.which("codex")
    if not codex:
        print("Không tìm thấy lệnh codex")
        return 2
    command = build(args.role, settings, codex)
    if args.dry_run:
        print(" ".join(command))
        return 0

    task = sys.stdin.read().strip()
    if not task:
        print("Thiếu nội dung việc được giao (đưa qua stdin)")
        return 2
    base = ".agents/skills/feature-flow"
    prompt = (
        f"Đọc {base}/SKILL.md, {base}/references/roles/_common.md và "
        f"{base}/references/roles/{args.role}.md, rồi làm đúng vai đó.\n\nViệc được giao:\n{task}\n"
    )
    return subprocess.run(command, input=prompt.encode("utf-8")).returncode


if __name__ == "__main__":
    sys.exit(main())
