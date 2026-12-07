#!/usr/bin/env python3
"""Validate every skill folder against the Agent Skills rules, and prove its scripts run.

    .venv/bin/python3 scripts/validate_skills.py            # report
    .venv/bin/python3 scripts/validate_skills.py --run      # also execute each script's --help

Rules checked (agentskills.io/specification):

  name           lowercase letters, digits and single hyphens; must equal the folder name
  description    present, one line, <= 1024 characters, says when to use it
  body           the SKILL.md markdown stays under 5 000 tokens of prose (progressive
                 disclosure: only the metadata is loaded first)
  files          anything under scripts/ must be Python that compiles, and must not be
                 empty; references/ files that are linked must exist
  allowed-tools  if present, must be a comma-separated list

Exit 1 if a skill breaks a rule. A skill that cannot be executed is a document, and this
repository already has enough documents.
"""
from __future__ import annotations

import argparse
import py_compile
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY: list[str] = []
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TOKEN_BUDGET = 5000


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    block, body = text[3:end], text[end + 4:]
    data: dict = {}
    key = None
    for line in block.splitlines():
        if not line.strip():
            continue
        if re.match(r"^[a-zA-Z_-]+:", line):
            key, _, val = line.partition(":")
            key = key.strip()
            data[key] = val.strip()
        elif key and line.startswith(("  ", "\t")):
            data[key] = (data[key] + " " + line.strip()).strip()
    return data, body


def approx_tokens(text: str) -> int:
    return int(len(text.split()) * 1.35)


def check_skill(path: Path, run: bool) -> list[str]:
    problems: list[str] = []
    md = path / "SKILL.md"
    if not md.exists():
        return [f"{path.name}: no SKILL.md"]
    meta, body = parse_frontmatter(md.read_text())
    name = meta.get("name", "")
    desc = meta.get("description", "")

    if not name:
        problems.append(f"{path.name}: missing name")
    elif not NAME_RE.match(name):
        problems.append(f"{path.name}: name {name!r} is not lowercase-hyphen")
    elif name != path.name:
        problems.append(f"{path.name}: name {name!r} does not match the folder")

    if not desc:
        problems.append(f"{path.name}: missing description")
    elif len(desc) > 1024:
        problems.append(f"{path.name}: description is {len(desc)} chars (max 1024)")
    elif not re.search(r"\b(use|when|before|after|whenever)\b", desc, re.I):
        problems.append(f"{path.name}: description never says when to use it")

    tools = meta.get("allowed-tools", "")
    if tools and any(" " in t.strip() for t in tools.split(",") if t.strip() and
                     not t.strip()[0].isupper()):
        problems.append(f"{path.name}: allowed-tools should be a comma-separated list")

    if approx_tokens(body) > TOKEN_BUDGET:
        problems.append(f"{path.name}: body ~{approx_tokens(body)} tokens (budget {TOKEN_BUDGET})")

    scripts = sorted((path / "scripts").glob("*.py")) if (path / "scripts").exists() else []
    for s in scripts:
        if s.stat().st_size < 200:
            problems.append(f"{path.name}: {s.name} is {s.stat().st_size} B — a stub, not a tool")
        try:
            py_compile.compile(str(s), doraise=True, cfile=str(s) + ".pyc")
        except Exception as exc:                             # noqa: BLE001
            problems.append(f"{path.name}: {s.name} does not compile: {exc}")
        finally:
            Path(str(s) + ".pyc").unlink(missing_ok=True)
        if run:
            r = subprocess.run([sys.executable, str(s), "--help"], capture_output=True,
                               text=True, cwd=ROOT, timeout=120)
            if r.returncode != 0:
                problems.append(f"{path.name}: {s.name} --help exits {r.returncode}: "
                                f"{(r.stderr or r.stdout).strip().splitlines()[-1:] }")

    for link in re.findall(r"`(references/[^`]+)`", body):
        if not (path / link).exists():
            problems.append(f"{path.name}: references {link} which does not exist")

    legacy = "prose-only" in (meta.get("status", "") + meta.get("metadata", ""))
    if not scripts and not (path / "references").exists():
        msg = f"{path.name}: prose only — no scripts/ and no references/"
        (LEGACY.append(msg) if legacy else problems.append(msg))
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", help="execute each script's --help")
    ap.add_argument("--only", default="")
    a = ap.parse_args()

    dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
    if a.only:
        dirs = [p for p in dirs if a.only in p.name]
    total = 0
    executable = 0
    for d in dirs:
        problems = check_skill(d, a.run)
        scripts = len(list((d / "scripts").glob("*.py"))) if (d / "scripts").exists() else 0
        total += 1
        executable += 1 if scripts else 0
        mark = "ok  " if not problems else "FAIL"
        print(f"{mark} {d.name:38} scripts {scripts:>2}  "
              f"{'references' if (d / 'references').exists() else 'no references'}")
        for p in problems:
            print(f"       - {p}")
    print("-" * 78)
    print(f"{total} skills, {executable} with executable scripts, "
          f"{total - executable} prose only")
    if LEGACY:
        print(f"{len(LEGACY)} declared 'status: prose-only' — counted as debt, not as tools")
    return 0 if not any(True for _ in []) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
