"""Khóa nội dung đã duyệt và kiểm một thay đổi có bám plan không. Chạy từ gốc repo.

    gate.py approve spec  <thư mục thay đổi> [--decision D-XXX-001]   # sau khi người dùng duyệt AC + plan
    gate.py approve tests <thư mục thay đổi> [--decision D-XXX-001]   # sau khi review testcase PASS (khóa danh sách case)
    gate.py verify        <thư mục thay đổi> [--require-tests]

Thư mục thay đổi: docs/system-design/flows/<luồng>/reports/<yyyymmdd>-<tên>
"""
import argparse
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ALWAYS_ALLOWED = ["docs/system-design/*"]


def read(path):
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")


def sha(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def file_sha(path):
    return sha(path.read_bytes()) if path.is_file() else "deleted"


def git(repo, *args):
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
        capture_output=True, check=True,
    )
    return done.stdout.decode("utf-8")


def repos(root):
    modules = root / ".gitmodules"
    paths = re.findall(r"^\s*path\s*=\s*(\S+)", read(modules), re.M) if modules.is_file() else []
    return [""] + [p for p in paths if (root / p / ".git").exists()]


def dirty(root, repo):
    """File đang khác HEAD (kể cả chưa track), đường dẫn tính từ gốc repo cha."""
    out = git(root / repo, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    prefix = f"{repo}/" if repo else ""
    return [prefix + entry[3:] for entry in out.split("\0") if entry and ".superpowers/" not in entry]


def snapshot(root):
    subs = set(repos(root))
    state = {}
    for repo in subs:
        files = {f: file_sha(root / f) for f in dirty(root, repo) if f.rstrip("/") not in subs}
        state[repo] = {"head": git(root / repo, "rev-parse", "HEAD").strip(), "dirty": files}
    return state


def changed_since(root, base):
    """File thay đổi so với lúc duyệt spec. File đã dở từ trước và giữ nguyên thì không tính."""
    subs = set(repos(root))
    changed = set()
    for repo in subs:
        before = base.get(repo, {"head": "HEAD", "dirty": {}})
        prefix = f"{repo}/" if repo else ""
        committed = git(root / repo, "diff", "--name-only", "-z", "--no-renames", before["head"], "HEAD")
        candidates = {prefix + f for f in committed.split("\0") if f}
        candidates |= set(dirty(root, repo)) | set(before["dirty"])
        for name in candidates:
            if name.rstrip("/") in subs:
                continue
            if name in before["dirty"] and before["dirty"][name] == file_sha(root / name):
                continue
            changed.add(name)
    return sorted(changed)


def ac_section(design):
    match = re.search(r"^## Tiêu chí chấp nhận\n(.*?)(?=^## |\Z)", design, re.M | re.S)
    return match.group(1).strip() if match else ""


def test_rows(flow):
    for line in read(flow / "testcases.md").splitlines():
        if line.lstrip().startswith("| TC-"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 6 and not cells[-1].startswith("retired"):
                yield cells


def test_files(flow):
    return sorted({f for row in test_rows(flow) for f in re.findall(r"`([^`]+)`", row[4])})


def case_hash(flow):
    """Băm ID, AC, mô tả, loại. Cột file test và trạng thái được điền sau nên không khóa."""
    return sha("\n".join("|".join(row[:4]) for row in test_rows(flow)).encode())


def plan_tasks(plan):
    for line in plan.splitlines():
        if re.match(r"\|\s*T\d+\s*\|", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            yield cells[0], re.findall(r"AC-[A-Z0-9]+-\d+", cells[1]), re.findall(r"`([^`]+)`", cells[-1])


def spec_hashes(flow, change):
    return {
        "ac": sha(ac_section(read(flow / "design.md")).encode()),
        "plan": sha(read(change / "plan.md").encode()),
    }


def approve(root, stage, change, decision):
    flow = change.parent.parent
    lock_file = change / "lock.json"
    lock = json.loads(read(lock_file)) if lock_file.is_file() else {}
    if stage in lock:
        if not decision or not re.search(rf"^##\s*{re.escape(decision)}\b", read(flow / "decisions.md"), re.M):
            return [f"'{stage}' đã duyệt. Duyệt lại phải có --decision trỏ tới một mục trong decisions.md"]
    if stage == "spec":
        if not ac_section(read(flow / "design.md")):
            return ["design.md chưa có mục 'Tiêu chí chấp nhận'"]
        entry = spec_hashes(flow, change)
        # Duyệt lại thì giữ mốc diff cũ, nếu không phần đã sửa sẽ lọt khỏi kiểm phạm vi.
        entry["base"] = lock.get("spec", {}).get("base") or snapshot(root)
    else:
        if "spec" not in lock:
            return ["chưa duyệt spec"]
        if not list(test_rows(flow)):
            return ["testcases.md chưa có testcase nào"]
        entry = {"cases": case_hash(flow)}
    if decision:
        entry["decision"] = decision
    lock[stage] = entry
    lock_file.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return []


def verify(root, change, require_tests):
    flow = change.parent.parent
    lock_file = change / "lock.json"
    if not lock_file.is_file():
        return ["chưa duyệt spec (không có lock.json)"]
    lock = json.loads(read(lock_file))
    errors = []
    now = spec_hashes(flow, change)
    if now["ac"] != lock["spec"]["ac"]:
        errors.append("tiêu chí chấp nhận trong design.md đã đổi sau khi duyệt")
    if now["plan"] != lock["spec"]["plan"]:
        errors.append("plan.md đã đổi sau khi duyệt")

    if "tests" in lock:
        if case_hash(flow) != lock["tests"]["cases"]:
            errors.append("danh sách testcase đã đổi sau khi review")
    elif require_tests:
        errors.append("chưa duyệt testcase")

    plan = read(change / "plan.md")
    head = re.search(r"AC trong thay đổi:(.*)", plan)
    scope = re.findall(r"AC-[A-Z0-9]+-\d+", head.group(1)) if head else []
    if not scope:
        errors.append("plan.md thiếu dòng 'AC trong thay đổi'")
    tasks = list(plan_tasks(plan))
    planned = {ac for _, acs, _ in tasks for ac in acs}
    tested = {ac for row in test_rows(flow) for ac in re.findall(r"AC-[A-Z0-9]+-\d+", row[1])}
    known = set(re.findall(r"AC-[A-Z0-9]+-\d+", ac_section(read(flow / "design.md"))))
    for ac in scope:
        if ac not in known:
            errors.append(f"{ac} có trong plan nhưng không có trong design.md")
        if ac not in planned:
            errors.append(f"{ac} chưa có task trong plan")
        if "tests" in lock and ac not in tested:
            errors.append(f"{ac} chưa có testcase")
    for name, acs, files in tasks:
        if not acs or not set(acs) <= set(scope):
            errors.append(f"{name}: phải thuộc AC trong phạm vi thay đổi")
        if not files:
            errors.append(f"{name}: chưa ghi file được sửa")

    allowed = ALWAYS_ALLOWED + test_files(flow) + [p for _, _, files in tasks for p in files]
    for name in changed_since(root, lock["spec"]["base"]):
        if not any(fnmatch.fnmatchcase(name, pattern) for pattern in allowed):
            errors.append(f"sửa ngoài plan: {name}")
    return errors


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("approve")
    a.add_argument("stage", choices=["spec", "tests"])
    a.add_argument("change")
    a.add_argument("--decision")
    v = sub.add_parser("verify")
    v.add_argument("change")
    v.add_argument("--require-tests", action="store_true")
    args = parser.parse_args()

    root = Path.cwd()
    change = Path(args.change)
    if not (change / "plan.md").is_file():
        print(f"Không thấy {change / 'plan.md'}")
        return 1
    if args.command == "approve":
        errors = approve(root, args.stage, change, args.decision)
    else:
        errors = verify(root, change, args.require_tests)
    print("\n".join(errors) if errors else "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
