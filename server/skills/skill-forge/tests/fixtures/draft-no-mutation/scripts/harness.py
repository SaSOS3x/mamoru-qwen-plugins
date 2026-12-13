#!/usr/bin/env python3
"""Мини-харнесс фикстуры draft-no-mutation: --mutate НАРОЧНО игнорируется.
Это не харнесс по соглашению (мутация не краснеет); гейт skill-forge обязан отклонить."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


text = (HERE / "SKILL.md").read_text(encoding="utf-8")
m = re.search(r'description: "(.*?)"', text, re.S)
check("description-limit", bool(m) and len(m.group(1)) <= 500)
check("name-matches-folder", f"name: {HERE.name}" in text)
sys.exit(1 if fails else 0)