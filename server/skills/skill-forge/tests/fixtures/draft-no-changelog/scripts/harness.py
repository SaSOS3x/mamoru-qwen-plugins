#!/usr/bin/env python3
"""Мини-харнесс фикстуры draft-no-changelog: описание <= 500, name совпадает с папкой.
--mutate портит КОПИЮ SKILL.md (описание длиннее 500) - проверка обязана поймать.
CHANGELOG.md у фикстуры нарочно нет: гейт skill-forge обязан отклонить."""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


text = (HERE / "SKILL.md").read_text(encoding="utf-8")
if MUTATE:
    with tempfile.TemporaryDirectory(prefix="draft-mut-") as td:
        p = Path(td) / "SKILL.md"
        p.write_text(text.replace('description: "', 'description: "' + "я" * 600, 1),
                     encoding="utf-8")
        text = p.read_text(encoding="utf-8")

m = re.search(r'description: "(.*?)"', text, re.S)
check("description-limit", bool(m) and len(m.group(1)) <= 500)
check("name-matches-folder", f"name: {HERE.name}" in text)
sys.exit(1 if fails else 0)