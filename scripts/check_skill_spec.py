#!/usr/bin/env python3
"""Mechanically check every RelayStack skill against the OneTool 规范 items we set out to fix."""
import pathlib, re, sys

ROOT = pathlib.Path("/Users/liancong/Documents/RelayStack/skills")
BOX = set("┌┐└┘│─▼►├┤┬┴┼→")
STANDARD = ("使用方法", "使用示例", "核心能力", "工作流程", "错误处理")


def check(skill: pathlib.Path) -> list[str]:
    md = skill / "SKILL.md"
    text = md.read_text(encoding="utf-8")
    bad = []

    fm = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not fm:
        return ["no frontmatter"]
    top = [l.split(":", 1)[0] for l in fm.group(1).splitlines() if l and not l.startswith((" ", "\t"))]
    extra = [k for k in top if k not in ("name", "description", "metadata", "license")]
    if extra:
        bad.append(f"non-standard frontmatter: {extra}")
    if "\n  version:" not in fm.group(1):
        bad.append("metadata.version missing")

    body = text[fm.end():]
    headings = re.findall(r"^## +(.+)$", body, re.M)
    hits = [s for s in STANDARD if any(s in h for h in headings)]
    if len(hits) < 2:
        bad.append(f"standard sections {hits} (<2)")

    if not any(("触发条件" in h or "适用场景" in h) for h in headings):
        bad.append("no 触发条件/适用场景 section")
    else:
        for h in headings:
            if "触发条件" in h or "适用场景" in h:
                seg = body.split(f"## {h}", 1)[1].split("\n## ", 1)[0]
                if "|---" not in seg.replace(" ", ""):
                    bad.append("触发条件 section has no table")
                break

    if not any("错误处理" in h for h in headings):
        bad.append("no 错误处理 section")
    else:
        for h in headings:
            if "错误处理" in h:
                seg = body.split(f"## {h}", 1)[1].split("\n## ", 1)[0]
                if "|---" not in seg.replace(" ", ""):
                    bad.append("错误处理 section has no table")
                break

    blocks = re.findall(r"```[a-z]*\n(.*?)```", body, re.S)
    if not any(BOX & set(b) for b in blocks):
        bad.append("no ASCII workflow diagram")

    if not (skill / "VERSION.md").is_file():
        bad.append("VERSION.md missing")
    elif "|---" not in (skill / "VERSION.md").read_text(encoding="utf-8").replace(" ", ""):
        bad.append("VERSION.md has no table")

    # skkill validate rejects TODO/FIXME anywhere in the body, including inside
    # inline code, so check the raw text rather than prose only.
    for marker in ("TODO", "FIXME", "HACK"):
        if marker in text:
            bad.append(f"{marker} marker present")
    if (skill / "README.md").exists():
        bad.append("README.md present")
    for hidden in skill.rglob(".*"):
        if hidden.name not in (".", ".."):
            bad.append(f"hidden file {hidden.name}")
    return bad


failures = 0
for skill in sorted(p for p in ROOT.iterdir() if p.is_dir()):
    problems = check(skill)
    if problems:
        failures += 1
        print(f"✖ {skill.name}")
        for p in problems:
            print(f"    - {p}")
    else:
        print(f"✔ {skill.name}")
print(f"\n{failures} skill(s) still failing local pre-check")
sys.exit(1 if failures else 0)
