#!/usr/bin/env python3
"""Харнесс навыка browse-like-user (класс external). Только stdlib.

Запуск из папки навыка:
    python scripts/harness.py            # exit 0 = статика проверена И браузерная среда готова
                                         # exit 2 = статика проверена, среды нет (причина в stdout)
                                         # exit 1 = провал статики
    python scripts/harness.py --mutate   # exit 1 = мутация покраснила статическую проверку

Статические проверки (всегда): фронтматтер (name=папка, description одной строкой ≤500,
триггеры в начале); тело не хардкодит имена инструментов чужих MCP/браузеров и имена чужих
оболочек; ссылки и упомянутые scripts/ существуют; ключевые правила поведения на сайте
присутствуют; секция ## Harness точно в формате контракта.

Живая часть требует браузерный MCP: признак готовности — env MAMORU_BROWSER_MCP=1.
Без него после статики exit 2 с причиной. Сам харнесс браузером не управляет (stdlib):
живой прогон по сайту выполняет агент в сессии по телу навыка.

--mutate: копия SKILL.md точечно портится (вставляется строка с хардкодом имён инструментов
get_page_text/browser_click) во временной папке; статическая проверка no-foreign-tool-names
ОБЯЗАНА её поймать. Если не поймала — FAIL mutation-not-red. Свои файлы навыка не мутируются.
"""
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent   # папка навыка
MUTATE = "--mutate" in sys.argv
fails = []


def check(name, ok, detail=""):
    print(("ok " if ok else "FAIL ") + name + ("" if ok or not detail else f"  [{detail}]"))
    if not ok:
        fails.append(name)
    return ok


# Имена инструментов чужих браузеров/MCP: тело говорит о действиях, а не об именах.
# Имена серверов как примеры (Playwright MCP, Chrome DevTools MCP) допустимы.
FORBIDDEN_TOOLS = [
    r"\bcomputer\b", r"\btabs_select\b", r"\bget_page_text\b", r"\bjavascript_tool\b",
    r"\bresize_window\b", r"\bform_input\b", r"\bscroll_to\b", r"\bbrowser_click\b",
    r"\bbrowser_navigate\b", r"\bbrowser_snapshot\b", r"\bbrowser_take_screenshot\b",
    r"playwright_", r"chrome_devtools", r"mcp__",
]
# Имена чужих оболочек/моделей: в теле навыка их быть не должно (история — в CHANGELOG).
FORBIDDEN_HARNESS = [r"\bDSH\b", r"DeepSeek", r"\bClaude\b", r"\bSonnet\b", r"\bpwsh\b",
                     r"CLAUDE_", r"AGENTS\.md"]

# Ключевые правила поведения на сайте (выжимка тела; каждое — отдельная проверка).
RULES = [
    ("rule-captcha-handoff", r"Капчу\s+не решай и не обходи"),
    ("rule-captcha-user", r"попроси пользователя пройти капчу самому"),
    ("rule-region-ui", r"Меняй его только через интерфейс сайта"),
    ("rule-pauses", r"Между действиями 1-4 с"),
    ("rule-no-fetch-substitute", r"не подменяй браузер"),
    ("rule-total-not-list-price", r"Считай итог, а не цену выдачи"),
    ("rule-cart-own-items", r"удали только то, что положил сам"),
    ("rule-no-checkout", r"Ничего не оформляй и не оплачивай"),
    ("rule-js-read-only", r"JS нужен только для чтения уже загруженной страницы"),
    ("rule-js-45s", r"45 с"),
    ("rule-actions-not-names", r"говорит о действиях, а не об именах"),
    ("rule-env-marker", r"MAMORU_BROWSER_MCP"),
]

HARNESS_LINES = [
    "Запуск: python scripts/harness.py [--mutate]   (из папки навыка)",
    "Ожидание: exit 0 = проверено; exit 1 = провал; exit 2 = среда не готова",
    "Класс: external",
    "Мутация: --mutate обязан покраснить хотя бы одну проверку",
]


def static_checks(root, suffix=""):
    """root — папка навыка (оригинал или копия с мутированным SKILL.md)."""
    local = []

    def chk(name, ok, detail=""):
        name = name + suffix
        print(("ok " if ok else "FAIL ") + name + ("" if ok or not detail else f"  [{detail}]"))
        if not ok:
            fails.append(name)
            local.append(name)
        return ok

    skill = root / "SKILL.md"
    if not chk("skill-md-exists", skill.is_file()):
        return local
    text = skill.read_text(encoding="utf-8")

    # --- фронтматтер ---
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    fm = m.group(1) if m else ""
    chk("frontmatter-present", bool(m))
    nm = re.search(r"^name:\s*(\S+)\s*$", fm, re.M)
    chk("frontmatter-name", bool(nm) and nm.group(1) == root.name,
        f"name={nm.group(1) if nm else None}, папка={root.name}")
    dm = re.search(r'^description:\s*"(.*)"\s*$', fm, re.M)
    desc = dm.group(1) if dm else ""
    chk("frontmatter-description-one-line", bool(dm) and "\n" not in desc)
    chk("frontmatter-description-500", 0 < len(desc) <= 500, f"{len(desc)} знаков")
    chk("frontmatter-triggers-first", desc.startswith("«") and "«найди на маркетплейсе»" in desc[:120],
        "триггеры должны быть в начале description")

    # --- имена чужих инструментов и оболочек ---
    body = text[m.end():] if m else text
    hits = [p for p in FORBIDDEN_TOOLS if re.search(p, body, re.I)]
    chk("no-foreign-tool-names", not hits, f"найдены: {hits}")
    hits_h = [p for p in FORBIDDEN_HARNESS if re.search(p, text, re.I)]
    chk("no-foreign-harness-names", not hits_h, f"найдены: {hits_h}")

    # --- ссылки и упомянутые скрипты существуют ---
    bad_links = []
    for lm in re.finditer(r"\]\(([^)\s]+)\)", text):
        target = lm.group(1)
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        if not (root / target).exists():
            bad_links.append(target)
    for pm in re.finditer(r"`((?:scripts|references)/[^`\s]+)`", text):
        if not (root / pm.group(1)).exists():
            bad_links.append(pm.group(1))
    chk("links-exist", not bad_links, f"битые: {bad_links}")
    chk("harness-script-exists", (root / "scripts" / "harness.py").is_file())

    # --- правила поведения на сайте ---
    for name, pat in RULES:
        chk(name, re.search(pat, text) is not None, f"нет паттерна: {pat}")

    # --- секция Harness в формате контракта ---
    hm = re.search(r"^## Harness\n(.*)$", text, re.M | re.S)
    sec = hm.group(1) if hm else ""
    chk("harness-section-present", bool(hm))
    chk("harness-section-proves", bool(re.search(r"^Доказывает: .+$", sec, re.M)))
    for line in HARNESS_LINES:
        chk("harness-line-" + line.split(":")[0].lower(), line in sec, f"нет строки: {line}")
    chk("harness-section-limits", bool(re.search(r"^Не покрывает: .+$", sec, re.M)))
    return local


def main():
    if MUTATE:
        with tempfile.TemporaryDirectory(prefix="blu_mut_") as td:
            tmp = Path(td) / HERE.name
            tmp.mkdir()
            original = (HERE / "SKILL.md").read_bytes()
            anchor = "## Порядок работы".encode("utf-8")
            if original.count(anchor) != 1:
                check("mutation-applied", False, "якорь не найден ровно один раз")
            else:
                poison = ("\nЧитай страницу инструментом get_page_text и кликай через browser_click.\n").encode("utf-8")
                mutated = original.replace(anchor, anchor + b"\n" + poison, 1)
                (tmp / "SKILL.md").write_bytes(mutated)
                shutil.copytree(HERE / "scripts", tmp / "scripts")
                check("mutation-applied", mutated != original)
                local = static_checks(tmp, suffix=" (mutated copy)")
                if any(n.startswith("no-foreign-tool-names") for n in local):
                    print("mutation red: статика поймала хардкод имён инструментов в копии (ожидаемый FAIL)")
                else:
                    check("mutation-not-red", False, "мутация не покраснила ни одну статическую проверку")
        print(f"итог: {'ПРОВАЛ' if fails else 'ПРОВЕРЕНО'} ({len(fails)} FAIL)")
        return 1 if fails else 0

    static_checks(HERE)
    if fails:
        print(f"итог: ПРОВАЛ ({len(fails)} FAIL)")
        return 1
    if os.environ.get("MAMORU_BROWSER_MCP") == "1":
        check("browser-mcp-env", True)
        print("живая часть: среда помечена готовой (MAMORU_BROWSER_MCP=1); "
              "прогон по сайту выполняет агент в сессии по телу навыка")
        print("итог: ПРОВЕРЕНО (0 FAIL)")
        return 0
    print("среда не готова: браузерный MCP не подключён (env MAMORU_BROWSER_MCP != 1); "
          "статические проверки прошли, живая часть не проверялась")
    return 2


if __name__ == "__main__":
    sys.exit(main())