#!/usr/bin/env python3
"""refresh_catalog.py - пересобрать server/catalog.json из финальных SKILL.md.

Запуск: python refresh_catalog.py  (из корня репозитория)
Берёт description из фронтматтера, triggers/paths/harness_class - из migrate.py.
"""
import json
import os
import re
import sys

from migrate import HC, PATHS, TRIGGERS, frontmatter

ROOT = os.path.dirname(os.path.abspath(__file__))
SK = os.path.join(ROOT, "server", "skills")


def fm_paths(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return None
    pm = re.search(r"^paths:\s*\n((?:\s+-\s+.+\n?)+)", m.group(1), re.M)
    if not pm:
        return None
    return [re.sub(r"^\s+-\s+", "", ln).strip().strip("\"'")
            for ln in pm.group(1).splitlines() if ln.strip()]


def main():
    cat = []
    for name in sorted(os.listdir(SK)):
        d = os.path.join(SK, name)
        if not os.path.isdir(d):
            continue
        text = open(os.path.join(d, "SKILL.md"), encoding="utf-8").read()
        fm = frontmatter(text)
        comp = "minecraft" if name in {
            "kubejs-neoforge-2101", "lostcities-biome-zones-mixin",
            "minecraft-worldgen-density-1-21", "modpack-port-neoforge",
            "neoforge-client-hud", "neoforge-dev-experiments", "neoforge-mod-configs",
            "sinytra-connector-server-patch", "tps-optimization-neoforge"} else "core"
        cat.append({
            "name": name,
            "description": fm.get("description", ""),
            "triggers": TRIGGERS.get(name, []),
            "paths": fm_paths(text) or PATHS.get(name, []),
            "harness_class": HC.get(name, "dev-run"),
            "component": comp,
        })
    out = os.path.join(ROOT, "server", "catalog.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=2)
    print(f"catalog.json: {len(cat)} навыков")
    return 0 if len(cat) == 16 else 1


if __name__ == "__main__":
    sys.exit(main())
