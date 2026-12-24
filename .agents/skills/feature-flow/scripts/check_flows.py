"""Kiểm tra docs/system-design: đủ file, có trong bảng luồng, ID không trùng, AC nào cũng có testcase.

Dùng: python check_flows.py [thư mục system-design]
"""
import re
import sys
from pathlib import Path

STATUSES = {"planned", "pass", "fail", "retired"}
FILES = ("design.md", "testcases.md", "decisions.md")


def read(path):
    return path.read_text(encoding="utf-8-sig")


def duplicates(items):
    return sorted({i for i in items if items.count(i) > 1})


def check(root, repo=Path(".")):
    errors = []
    readme = root / "README.md"
    if not readme.is_file():
        return [f"Thiếu {readme}"]
    index = read(readme)
    codes = {}
    flows = root / "flows"
    for flow in sorted(p for p in flows.glob("*") if p.is_dir()) if flows.is_dir() else []:
        name = flow.name
        missing = [f for f in FILES if not (flow / f).is_file()]
        if missing:
            errors.append(f"{name}: thiếu {', '.join(missing)}")
            continue
        if f"flows/{name}/" not in index:
            errors.append(f"{name}: chưa có trong bảng luồng của README.md")
        design = read(flow / "design.md")
        match = re.search(r"Mã luồng:\s*([A-Z0-9]+)", design)
        if not match:
            errors.append(f"{name}: design.md thiếu 'Mã luồng'")
            continue
        code = match.group(1)
        if code in codes:
            errors.append(f"{name}: trùng mã {code} với {codes[code]}")
        codes[code] = name

        acs = re.findall(rf"^\s*-\s*(AC-{code}-\d+)", design, re.M)
        errors += [f"{name}: trùng {i}" for i in duplicates(acs)]
        if not acs:
            errors.append(f"{name}: chưa có tiêu chí chấp nhận")

        rows = [
            [c.strip() for c in line.strip().strip("|").split("|")]
            for line in read(flow / "testcases.md").splitlines()
            if line.lstrip().startswith("| TC-")
        ]
        errors += [f"{name}: trùng {i}" for i in duplicates([r[0] for r in rows])]
        covered = set()
        for row in rows:
            if len(row) < 6 or not re.fullmatch(rf"TC-{code}-\d+", row[0]):
                errors.append(f"{name}: dòng testcase sai định dạng: {row[0]}")
                continue
            status = row[-1].split()[0] if row[-1] else ""
            if status not in STATUSES:
                errors.append(f"{name}: {row[0]} trạng thái lạ '{row[-1]}'")
            if row[3].endswith("-real") and status in {"pass", "fail"} and "e2e-real/" not in row[4]:
                errors.append(f"{name}: {row[0]} loại {row[3]} phải có file test trong e2e-real/")
            if status in {"pass", "fail"}:
                files = re.findall(r"`([^`]+)`", row[4])
                ids = (row[0], row[0].replace("-", "_"))
                missing_files = [f for f in files if not (repo / f).is_file()]
                if not files or missing_files:
                    errors.append(f"{name}: {row[0]} file test không tồn tại: {missing_files or row[4]}")
                elif not any(i in read(repo / f) for f in files for i in ids):
                    errors.append(f"{name}: {row[0]} không thấy ID trong file test")
            used = re.findall(rf"AC-{code}-\d+", row[1])
            errors += [f"{name}: {row[0]} trỏ tới {a} không có trong design.md" for a in used if a not in acs]
            if status != "retired":
                covered.update(used)
        errors += [f"{name}: {a} chưa có testcase" for a in acs if a not in covered]

        decisions = re.findall(rf"^##\s*(D-{code}-\d+)", read(flow / "decisions.md"), re.M)
        errors += [f"{name}: trùng {i}" for i in duplicates(decisions)]
    return errors


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/system-design")
    problems = check(root)
    print("\n".join(problems) if problems else "OK")
    sys.exit(1 if problems else 0)
