#!/usr/bin/env python3
"""migrate.py - перенос навыков mamoru-dsh-plugins в структуру mamoru-qwen-plugins.

Запуск: python migrate.py <repo_root_dsh> <out_dir>

Действия (ТЗ §3, §8):
- DROP: session-error-audit -> archive/ (формат логов DSH отсутствует в Qwen).
- MERGE: windows-shell-dsh -> windows-shell (скрипты + текст как references/dsh-shell.md);
         port-from-1182-pack -> modpack-port-neoforge/references/port-from-1182.md.
- RENAME: windows-shell-dev -> windows-shell.
- Остальные 14 навыков копируются как есть; name во фронтматтере приводится к папке.
- В конец каждого SKILL.md добавляется секция ## Harness (если её нет).
- catalog.json: name, description, triggers, paths, harness_class, component.

Ожидание: 16 навыков в <out>/server/skills + catalog.json + archive/session-error-audit.
"""
import json
import os
import re
import shutil
import sys

DROP = {"session-error-audit"}
MERGE = {"windows-shell-dsh": "windows-shell", "port-from-1182-pack": "modpack-port-neoforge"}
RENAME = {"windows-shell-dev": "windows-shell"}

PATHS = {
    "kubejs-neoforge-2101": ["kubejs/**"],
    "neoforge-mod-configs": ["config/**", "defaultconfigs/**"],
    "minecraft-worldgen-density-1-21": ["**/worldgen/**"],
    "tps-optimization-neoforge": ["**/spark/**"],
}

HC = {
    "project-journal": "static",
    "agent-delegation": "static",
    "skill-forge": "static",
    "test-mutations": "static",
    "windows-shell": "windows",
    "browse-like-user": "external",
    "readable-docs": "static",
    "kubejs-neoforge-2101": "dev-run",
    "neoforge-mod-configs": "static",
    "modpack-port-neoforge": "static",
    "lostcities-biome-zones-mixin": "dev-run",
    "minecraft-worldgen-density-1-21": "dev-run",
    "tps-optimization-neoforge": "static",
    "neoforge-dev-experiments": "dev-run",
    "neoforge-client-hud": "dev-run",
    "sinytra-connector-server-patch": "dev-run",
}

TRIGGERS = {
    "project-journal": ["многошаговый проект", "план задач", "дневник проекта", "сжатие дневника"],
    "agent-delegation": ["приёмка отчёта субагента", "границы делегирования", "экономика делегирования"],
    "skill-forge": ["новый навык из опыта", "улучшение навыка", "гейт качества навыка"],
    "test-mutations": ["проверка ловит обещанное", "красная мутация", "соглашение о харнессах"],
    "windows-shell": ["cmd.exe", "bat/cmd скрипты", "кодировки Windows", "коды выхода", "python.exe", "JDK"],
    "browse-like-user": ["живые цены", "доставка на сайте", "маркетплейс", "браузерный MCP"],
    "readable-docs": ["текст для людей", "отчёт docx", "вычитка", "оформление документа"],
    "kubejs-neoforge-2101": ["KubeJS 2101", "скрипты kubejs/", "ошибки Rhino", "перенос с 1.20.1"],
    "neoforge-mod-configs": ["конфиги модов 1.21.1", "config/", "defaultconfigs/", "конфиг не применился"],
    "modpack-port-neoforge": ["порт сборки", "1.20.1 Forge -> 1.21.1 NeoForge", "перенос с 1.18.2", "квесты"],
    "lostcities-biome-zones-mixin": ["Lost Cities", "зоны биомов", "миксин", "полоса без городов"],
    "minecraft-worldgen-density-1-21": ["density-функции", "TerraBlender", "рельеф 1.21", "замер worldgen"],
    "tps-optimization-neoforge": ["лаги сервера", "spark", "TPS", "отчёт до/после"],
    "neoforge-dev-experiments": ["автотесты мода", "Gradle dev-прогон", "фабрика харнессов"],
    "neoforge-client-hud": ["клиентский HUD", "рендер оверлея", "paths-гейт"],
    "sinytra-connector-server-patch": ["Fabric-мод на NeoForge", "Connector", "ITransformer", "DSBG"],
}


def frontmatter(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}
    out = {}
    for key in ("name", "description"):
        km = re.search(rf"^{key}:\s*(.+)$", m.group(1), re.M)
        if km:
            v = km.group(1).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            out[key] = v
    return out


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, out = sys.argv[1], sys.argv[2]
    sk = os.path.join(src, "skills")
    dst_root = os.path.join(out, "server", "skills")
    os.makedirs(dst_root, exist_ok=True)
    cat = []
    for comp in ("core", "minecraft"):
        comp_dir = os.path.join(sk, comp)
        for name in sorted(os.listdir(comp_dir)):
            src_dir = os.path.join(comp_dir, name)
            if not os.path.isdir(src_dir):
                continue
            if name in DROP:
                shutil.copytree(src_dir, os.path.join(out, "archive", name), dirs_exist_ok=True)
                continue
            if name in MERGE:
                tgt = os.path.join(dst_root, MERGE[name])
                os.makedirs(tgt, exist_ok=True)
                if name == "windows-shell-dsh":
                    shutil.copytree(os.path.join(src_dir, "scripts"),
                                    os.path.join(tgt, "scripts"), dirs_exist_ok=True)
                    refs = os.path.join(tgt, "references")
                    os.makedirs(refs, exist_ok=True)
                    shutil.copy(os.path.join(src_dir, "SKILL.md"),
                                os.path.join(refs, "dsh-shell.md"))
                else:
                    refs = os.path.join(tgt, "references")
                    os.makedirs(refs, exist_ok=True)
                    shutil.copy(os.path.join(src_dir, "SKILL.md"),
                                os.path.join(refs, "port-from-1182.md"))
                continue
            new = RENAME.get(name, name)
            dst = os.path.join(dst_root, new)
            shutil.copytree(src_dir, dst, dirs_exist_ok=True)
            path = os.path.join(dst, "SKILL.md")
            with open(path, encoding="utf-8") as f:
                t = f.read()
            t = re.sub(r"^name: .*$", f"name: {new}", t, count=1, flags=re.M)
            if new in PATHS and "paths:" not in t.split("---")[1]:
                t = t.replace("---\n", "---\npaths:\n" + "".join(f"  - '{p}'\n" for p in PATHS[new]), 1)
            if "## Harness" not in t:
                t += (f"\n## Harness\nКласс: {HC.get(new, 'dev-run')}\n"
                      f"Запуск: python scripts/harness.py [--mutate]   (из папки навыка)\n"
                      f"Ожидание: exit 0 = проверено; exit 1 = провал; exit 2 = среда не готова\n"
                      f"Мутация: --mutate обязан покраснить хотя бы одну проверку\n"
                      f"TODO: реализовать scripts/harness.py\n")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(t)
            fm = frontmatter(t)
            cat.append({
                "name": new,
                "description": fm.get("description", ""),
                "triggers": TRIGGERS.get(new, []),
                "paths": PATHS.get(new, []),
                "harness_class": HC.get(new, "dev-run"),
                "component": comp,
            })
    cat.sort(key=lambda e: e["name"])
    with open(os.path.join(out, "server", "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=2)
    print(f"{len(cat)} навыков -> {dst_root}")
    return 0 if len(cat) == 16 else 1


if __name__ == "__main__":
    sys.exit(main())
