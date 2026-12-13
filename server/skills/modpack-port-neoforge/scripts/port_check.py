#!/usr/bin/env python3
"""Статическая проверка папки сборки/мода на правила порта 1.20.1 Forge -> 1.21.1 NeoForge - скрипт навыка
modpack-port-neoforge. Правила взяты из прозы навыка и references/port-from-1182.md; только проверяемая статика
по файлам .json/.snbt/.js/.toml/.cfg и по путям датапаков, без запуска игры.

CLI:   python scripts/port_check.py <dir>
stdout JSON: {"violations":[{"file","line","rule","message"}]}
exit 0 = чисто; 1 = есть нарушения; 2 = ошибка использования/среды.

Правила (rule):
  forge-import        - net.minecraftforge в скриптах/конфигах (остаток Forge; -> net.neoforged.neoforge)
  forge-onevent       - onForgeEvent(...) в .js (KubeJS 1802; -> NativeEvents.onEvent('net.neoforged...'))
  forge-tag-ns        - пространство имён тега forge: (-> c:)
  plural-data-folder  - plural-папки датапака: loot_tables/recipes/advancements/structures, tags/blocks|items|entity_types
                        (-> loot_table/recipe/advancement/structure, tags/block|item|entity_type)
  set-nbt             - loot-функция set_nbt (-> set_custom_data)
  looting-enchant     - loot-функция looting_enchant (удалена в 1.21.1)
  stored-enchantments - StoredEnchantments (-> set_enchantments; sweeping -> sweeping_edge)
  zombie-extreme-old  - zombie_extreme:devastated|bomber|patient_zero (переименованы в 1.21.1:
                        devestated / explosive_infected / zero_patient)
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

CONTENT_RULES = [
    ("forge-import", re.compile(r"net\.minecraftforge"),
     "остаток Forge: net.minecraftforge; в NeoForge 1.21.1 -> net.neoforged.neoforge"),
    ("forge-onevent", re.compile(r"\bonForgeEvent\s*\("),
     "KubeJS 1802 onForgeEvent; в 2101 -> NativeEvents.onEvent('net.neoforged.neoforge....Event', cb) + try/catch"),
    ("forge-tag-ns", re.compile(r"(?<![\w.])forge:[a-z0-9_]"),
     "тег пространства forge:; в 1.21.1 -> c:"),
    ("set-nbt", re.compile(r"\bset_nbt\b"),
     "loot-функция set_nbt; в 1.21.1 -> set_custom_data (компоненты)"),
    ("looting-enchant", re.compile(r"\blooting_enchant\b"),
     "loot-функция looting_enchant удалена в 1.21.1"),
    ("stored-enchantments", re.compile(r"\bStoredEnchantments\b"),
     "StoredEnchantments (NBT); в 1.21.1 -> set_enchantments (sweeping -> sweeping_edge)"),
    ("zombie-extreme-old", re.compile(r"zombie_extreme:(devastated|bomber|patient_zero)\b"),
     "старый id Zombie Extreme; в 1.21.1: devastated->devestated, bomber->explosive_infected, patient_zero->zero_patient"),
]

PLURAL_SEGMENTS = {"loot_tables", "recipes", "advancements", "structures"}
PLURAL_TAGS = {"blocks", "items", "entity_types"}


def path_violations(rel):
    parts = Path(rel).parts
    out = []
    for i, seg in enumerate(parts):
        if seg in PLURAL_SEGMENTS:
            out.append((i, seg))
        if seg == "tags" and i + 1 < len(parts) and parts[i + 1] in PLURAL_TAGS:
            out.append((i + 1, parts[i + 1]))
    return out


def scan(root):
    violations = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS:
            continue
        rel = p.relative_to(root).as_posix()
        # правила по пути (plural-папки датапака)
        for _, seg in path_violations(rel):
            singular = {"loot_tables": "loot_table", "recipes": "recipe", "advancements": "advancement",
                        "structures": "structure", "blocks": "block", "items": "item",
                        "entity_types": "entity_type"}.get(seg, seg)
            violations.append({"file": rel, "line": 1, "rule": "plural-data-folder",
                               "message": f"plural-папка датапака '{seg}'; в 1.21.1 -> '{singular}'"})
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception as e:
            violations.append({"file": rel, "line": 1, "rule": "read-error",
                               "message": f"не прочитан: {e.__class__.__name__}"})
            continue
        for ln, line in enumerate(lines, 1):
            for rule, rx, msg in CONTENT_RULES:
                if rule == "forge-onevent" and p.suffix.lower() != ".js":
                    continue
                if rx.search(line):
                    violations.append({"file": rel, "line": ln, "rule": rule, "message": msg})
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