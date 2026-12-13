#!/usr/bin/env python3
"""check_skills.py - проверка репозитория mamoru-qwen-plugins перед коммитом.

Раскладка: server/skills/<навык>/SKILL.md (плоско, 16 навыков), локальный проводник
skills/mamoru-guide/SKILL.md, обвязка плагина plugin.json + mcp.json.

Проверки:
1. Фронтматтер каждого SKILL.md: name kebab-case = папка, description ≤500 знаков, одна строка.
2. Нет следов Claude Code и DSH-специфики в телах навыков (референсы-архивы не проверяются).
3. Ссылки scripts/... references/... tests/... существуют рядом с навыком.
4. CHANGELOG.md есть у каждого навыка.
5. Секция ## Harness с классом и scripts/harness.py есть у каждого навыка.
6. catalog.json: 16 записей, имена совпадают с папками, классы валидны.
7. plugin.json/mcp.json: обвязка указывает на существующий server/main.py.
8. server/agents: qwen активный, deepseek/claude заглушки.
9. Проводник skills/mamoru-guide/SKILL.md валиден.

Запуск: python check_skills.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(ROOT, "server", "skills")
MAX_DESCRIPTION = 500
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PATH_RE = re.compile(r"(?<![\w/.-])((?:scripts|references|assets|tests|templates)/[A-Za-z0-9_.\-/<>*?]+)")
BANNED = ["CLAUDE_SKILL_DIR", "CLAUDE_PLUGIN_ROOT", "~/.claude", ".claude/skills",
          "claude plugin", "$DSH_HOME", "session.v4.jsonl", "dsh headless"]
CLASSES = {"static", "windows", "dev-run", "external"}
EXPECTED = 16

problems = []


def fail(msg):
    problems.append(msg)


def parse_frontmatter(text, label):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        fail(f"{label}: нет фронтматтера")
        return None
    fm = m.group(1)
    name = re.search(r"^name:\s*(.+)$", fm, re.M)
    desc = re.search(r"^description:\s*(.+)$", fm, re.M)
    if not name or not desc:
        fail(f"{label}: во фронтматтере нет name/description")
        return None
    name = name.group(1).strip().strip("\"'")
    desc = desc.group(1).strip()
    if len(desc) >= 2 and desc[0] == desc[-1] and desc[0] in "\"'":
        desc = desc[1:-1]
    if not NAME_RE.match(name):
        fail(f"{label}: name '{name}' не kebab-case")
    if len(desc) > MAX_DESCRIPTION:
        fail(f"{label}: description {len(desc)} знаков > {MAX_DESCRIPTION}")
    if "\n" in desc:
        fail(f"{label}: description не одной строкой")
    return name, desc


def check_skill(folder, name):
    label = f"server/skills/{name}"
    path = os.path.join(folder, "SKILL.md")
    if not os.path.isfile(path):
        fail(f"{label}: нет SKILL.md")
        return
    text = open(path, encoding="utf-8").read()
    fm = parse_frontmatter(text, label)
    if fm and fm[0] != name:
        fail(f"{label}: name '{fm[0]}' != имени папки")
    for token in BANNED:
        if token in text:
            fail(f"{label}: остался след {token}")
    for rel in sorted(set(PATH_RE.findall(text))):
        if any(ch in rel for ch in "<>*?"):
            continue  # шаблон-плейсхолдер, не конкретный файл
        if not os.path.exists(os.path.join(folder, rel.rstrip("/"))):
            fail(f"{label}: ссылка на {rel}, файла нет")
    if not os.path.isfile(os.path.join(folder, "CHANGELOG.md")):
        fail(f"{label}: нет CHANGELOG.md")
    hm = re.search(r"^## Harness\s*$(.*)", text, re.M | re.S)
    if not hm:
        fail(f"{label}: нет секции ## Harness")
    else:
        cm = re.search(r"^Класс:\s*(\S+)", hm.group(1), re.M)
        if not cm or cm.group(1) not in CLASSES:
            fail(f"{label}: в ## Harness нет валидного Класса")
        if "TODO" in hm.group(1):
            fail(f"{label}: в ## Harness остался TODO")
    if not os.path.isfile(os.path.join(folder, "scripts", "harness.py")):
        fail(f"{label}: нет scripts/harness.py")


def check_catalog(names):
    path = os.path.join(ROOT, "server", "catalog.json")
    if not os.path.isfile(path):
        fail("server/catalog.json: нет файла")
        return
    cat = json.load(open(path, encoding="utf-8"))
    if len(cat) != EXPECTED:
        fail(f"catalog.json: {len(cat)} записей, ожидалось {EXPECTED}")
    cat_names = {e["name"] for e in cat}
    if cat_names != set(names):
        fail(f"catalog.json: имена не совпадают с папками: {cat_names ^ set(names)}")
    for e in cat:
        if e.get("harness_class") not in CLASSES:
            fail(f"catalog.json: {e['name']} неверный harness_class")
        if not e.get("description"):
            fail(f"catalog.json: {e['name']} пустое description")


def check_plugin():
    pj = os.path.join(ROOT, "plugin.json")
    mj = os.path.join(ROOT, "mcp.json")
    if not os.path.isfile(pj):
        fail("plugin.json: нет файла")
    else:
        m = json.load(open(pj, encoding="utf-8"))
        for k in ("name", "version", "description"):
            if not m.get(k):
                fail(f"plugin.json: нет {k}")
    if not os.path.isfile(mj):
        fail("mcp.json: нет файла")
        return
    m = json.load(open(mj, encoding="utf-8"))
    srv = (m.get("mcpServers") or {}).get("mamoru")
    if not srv:
        fail("mcp.json: нет mcpServers.mamoru")
        return
    args = srv.get("args") or []
    if not any("server/main.py" in a.replace("\\", "/") for a in args):
        fail("mcp.json: args не указывают на server/main.py")
    main = os.path.join(ROOT, "server", "main.py")
    if not os.path.isfile(main):
        fail("server/main.py: нет файла")
    if srv.get("trust"):
        fail("mcp.json: trust:true запрещён по умолчанию (ТЗ §7)")
    guide = os.path.join(ROOT, "skills", "mamoru-guide", "SKILL.md")
    if not os.path.isfile(guide):
        fail("skills/mamoru-guide/SKILL.md: нет проводника")
    else:
        parse_frontmatter(open(guide, encoding="utf-8").read(), "mamoru-guide")


def check_agents():
    adir = os.path.join(ROOT, "server", "agents")
    for agent, status in (("qwen", "active"), ("deepseek", "stub"), ("claude", "stub")):
        p = os.path.join(adir, f"{agent}.json")
        if not os.path.isfile(p):
            fail(f"server/agents/{agent}.json: нет файла")
            continue
        prof = json.load(open(p, encoding="utf-8"))
        if prof.get("status") != status:
            fail(f"agents/{agent}: status={prof.get('status')}, ожидался {status}")


def main():
    if not os.path.isdir(SKILLS):
        print(f"нет папки {SKILLS}")
        return 1
    names = sorted(d for d in os.listdir(SKILLS)
                   if os.path.isdir(os.path.join(SKILLS, d)))
    for name in names:
        check_skill(os.path.join(SKILLS, name), name)
    check_catalog(names)
    check_plugin()
    check_agents()
    for p in problems:
        print(f"FAIL {p}")
    print(f"{len(names)} навыков, замечаний: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
