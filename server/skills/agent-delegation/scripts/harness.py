#!/usr/bin/env python3
"""Харнесс навыка agent-delegation (класс static, дельта к встроенному навыку).

Доказывает: чек-лист приёмки отчётов из раздела 4 SKILL.md на фикстурах -
хороший отчёт проходит, отчёт без доказательств и отчёт с выдуманными
результатами отклоняются; структура дельты (описание «дополняет встроенный»,
принцип выбора модели, effort не поддержан) на месте.

--mutate убирает доказательства из КОПИИ хорошего отчёта: приёмка обязана
его отклонить. Свои файлы навыка не трогаем. Коды: 0 проверено, 1 провал,
2 среда не готова.
"""
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
FIX = HERE / "tests" / "fixtures"

fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


# Чек-лист приёмки из раздела 4 SKILL.md (детерминированная часть).
SECTIONS = ["Изменённые файлы:", "Проверки:", "Не сделано:",
            "Ошибки по ходу:", "Расхождения с решениями:"]
# Доказательство: числа счёта, код выхода, путь к логу/выводу, ссылка файл:строка.
EVIDENCE = re.compile(r"\d+ из \d+|\bexit \d+|\bкод \d+|[\w./\\-]+\.(log|txt|json)|[\w./\\-]+:\d+")
BANNED = ["должно работать", "всё зелёное", "все тесты прошли"]


def accept(text):
    """Приёмка отчёта: список нарушений (пусто = принят)."""
    problems = []
    for s in SECTIONS:
        if s not in text:
            problems.append(f"нет раздела {s}")
    # Каждая строка проверок несёт доказательство, а не обещание.
    m = re.search(r"Проверки:\n(.*?)(?=\n[А-ЯA-Z][^\n]*:|\Z)", text, re.S)
    lines = [l.strip() for l in (m.group(1).splitlines() if m else []) if l.strip()]
    if not lines:
        problems.append("проверки пусты")
    for l in lines:
        if not EVIDENCE.search(l):
            problems.append(f"проверка без доказательства: {l[:60]}")
    low = text.lower()
    for b in BANNED:
        if b in low:
            problems.append(f"запрещённая фраза: {b}")
    if "проверено" in low and not EVIDENCE.search(text):
        problems.append("«проверено» без доказательства")
    return problems


def main():
    good = FIX / "report_good.md"
    noev = FIX / "report_no_evidence.md"
    fab = FIX / "report_fabricated.md"
    for p in (good, noev, fab):
        if not p.is_file():
            print(f"среда не готова: нет фикстуры {p}")
            return 2

    with tempfile.TemporaryDirectory(prefix="ad-harness-") as td:
        g = Path(td) / "report_good.md"
        g.write_text(good.read_text(encoding="utf-8"), encoding="utf-8")
        if MUTATE:
            # Порча: убрать доказательства из проверок хорошего отчёта.
            t = g.read_text(encoding="utf-8")
            t = t.replace(" - 7 из 9 прошли, лог tests/pytest.log", " - всё зелёное")
            t = t.replace(" - exit 0, вывод в step3.log", " - проверено")
            g.write_text(t, encoding="utf-8")

        # 1. Хороший отчёт принимается (в --mutate он испорчен и обязан отклониться).
        problems = accept(g.read_text(encoding="utf-8"))
        check("accept-good-report", not problems)

        # 2. Отчёт без доказательств отклоняется.
        problems = accept(noev.read_text(encoding="utf-8"))
        check("reject-no-evidence", bool(problems))

        # 3. Отчёт с выдуманными результатами отклоняется.
        problems = accept(fab.read_text(encoding="utf-8"))
        check("reject-fabricated", any("должно работать" in p for p in problems))

        # 4. Приёмка различает: хороший и испорченный отчёт дают разные вердикты.
        verdicts = {accept(good.read_text(encoding="utf-8")) == [],
                    accept(noev.read_text(encoding="utf-8")) == []}
        check("acceptance-discriminates", verdicts == {True, False})

    # 5. Структура дельты: описание, принцип выбора модели, effort, формат Harness.
    skill = (HERE / "SKILL.md").read_text(encoding="utf-8")
    desc = re.search(r'description: "(.*?)"\n', skill, re.S)
    harness_sec = re.search(r"^## Harness\n(.*?)\Z", skill, re.M | re.S)
    need = ["Доказывает:", "Запуск:", "Ожидание:", "Класс: static", "Мутация:", "Не покрывает:"]
    check("delta-structure",
          bool(desc) and len(desc.group(1)) <= 500
          and "дополняет встроенный" in desc.group(1).lower()
          and "name: agent-delegation" in skill
          and "model: fast" in skill and "authType:modelId" in skill
          and "effort" in skill and "не поддержан" in skill
          and "deepseek-flash" not in skill and "reasoning_effort" not in skill
          and bool(harness_sec) and all(s in harness_sec.group(1) for s in need)
          and "TODO" not in skill)

    if MUTATE and not fails:
        check("mutation-not-red", False)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())