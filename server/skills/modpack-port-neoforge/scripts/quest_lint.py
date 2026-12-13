#!/usr/bin/env python3
"""Статическая проверка квестов FTB Quests после порта сборки - скрипт навыка modpack-port-neoforge.
Правила из прозы навыка (раздел «FTB Quests text and file rules» и «Conversion rules»); только проверяемая
статика по файлам .json/.snbt/.js/.toml/.cfg, без запуска игры.

CLI:   python scripts/quest_lint.py <dir>
stdout JSON: {"violations":[{"file","line","rule","message"}]}
exit 0 = чисто; 1 = есть нарушения; 2 = ошибка использования/среды.

Правила (rule):
  quest-id-top-bit    - 16-_hex id объекта >= 0x8000000000000000: при загрузке заменяется СЛУЧАЙНЫМ id,
                        chapter.<id>.title указывает в никуда («Unnamed»); держи старший бит 0
  quest-text-format   - неэкранированные & или § перед пробелом/концом строки (regex из прозы (?<!\\\\)[&§](\\s|$)):
                        FTB Library покажет «Invalid formatting!» вместо текста; literal & пиши как \\&
                        (в SNBT/JSON источнике \\\\&). Строку, кончающуюся на '{', статически не отличить от
                        открытия compound - это граница проверки (см. харнесс).
  quest-legacy-tag    - NBT-поле tag: {...} / "tag": {...} у предмета квеста (-> components:
                        custom_data / potion_contents / stored_enchantments / patchouli:book)
  quest-kubejs-ns     - пространство имён kubejs: у предмета квеста (-> <namespace пака>:x)
  quest-itemfilters   - пространство имён itemfilters: (Item Filters -> FTB Filter System item_tag(<tag>),
                        нужен FTB XMod Compat)
"""
import argparse
import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass

EXTS = {".json", ".snbt", ".js", ".toml", ".cfg"}
ID_EXT = {".json", ".snbt"}

HEX16 = re.compile(r"\b[0-9A-Fa-f]{16}\b")
TEXT_BAD = re.compile(r"(?<!\\)[&§](\s|$)")
LEGACY_TAG = re.compile(r'(?<!\w)tag"?\s*:\s*\{')
KUBEJS_NS = re.compile(r"(?<![\w.])kubejs:[a-z0-9_]")
ITEMFILTERS_NS = re.compile(r"(?<![\w.])itemfilters:[a-z0-9_]")


def scan(root):
    violations = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS:
            continue
        rel = p.relative_to(root).as_posix()
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception as e:
            violations.append({"file": rel, "line": 1, "rule": "read-error",
                               "message": f"не прочитан: {e.__class__.__name__}"})
            continue
        for ln, line in enumerate(lines, 1):
            if p.suffix.lower() in ID_EXT:
                for tok in HEX16.findall(line):
                    if int(tok, 16) >= 0x8000000000000000:
                        violations.append({"file": rel, "line": ln, "rule": "quest-id-top-bit",
                                           "message": f"id {tok} >= 0x8000000000000000: FTB заменит случайным id; держи старший бит 0"})
            if TEXT_BAD.search(line):
                violations.append({"file": rel, "line": ln, "rule": "quest-text-format",
                                   "message": "неэкранированный &/§ перед пробелом/концом строки: FTB покажет Invalid formatting; экранируй \\& (в источнике \\\\&)"})
            if LEGACY_TAG.search(line):
                violations.append({"file": rel, "line": ln, "rule": "quest-legacy-tag",
                                   "message": "NBT tag: {...} у предмета; в 2101 -> components (custom_data / potion_contents / stored_enchantments / patchouli:book)"})
            if KUBEJS_NS.search(line):
                violations.append({"file": rel, "line": ln, "rule": "quest-kubejs-ns",
                                   "message": "пространство kubejs:; замени на <namespace пака>:x"})
            if ITEMFILTERS_NS.search(line):
                violations.append({"file": rel, "line": ln, "rule": "quest-itemfilters",
                                   "message": "itemfilters: (Item Filters); -> FTB Filter System item_tag(<tag>), нужен FTB XMod Compat"})
    return violations


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    a = ap.parse_args()
    root = Path(a.dir)
    if not root.is_dir():
        print(f"dir не папка: {root}", file=sys.stderr)
        sys.exit(2)
    violations = scan(root)
    print(json.dumps({"violations": violations}, ensure_ascii=False, indent=2))
    sys.exit(1 if violations else 0)


if __name__ == "__main__":
    main()