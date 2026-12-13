#!/usr/bin/env python3
"""Харнесс навыка skill-forge (класс static): симуляция гейта качества.

Гейт (раздел «Гейт качества» SKILL.md): черновик принимается, только если
у него есть SKILL.md с фронтматтером, CHANGELOG с записью что/когда/почему и
харнесс с КРАСНОЙ МУТАЦИЕЙ (база exit 0, --mutate exit 1). Проверяется на
фикстурах-черновиках tests/fixtures/draft-*: хороший проходит, без мутации и
без CHANGELOG отклоняются.

--mutate убирает доказательство мутации из КОПИИ хорошего черновика (его
харнесс перестаёт краснеть) - гейт обязан отклонить. Свои файлы навыка не
трогаем. Коды: 0 проверено, 1 провал, 2 среда не готова.
"""
import re
import shutil
import subprocess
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


def run_harness(d, mutate):
    h = d / "scripts" / "harness.py"
    return subprocess.run([sys.executable, str(h)] + (["--mutate"] if mutate else []),
                          cwd=d, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def gate(d):
    """Гейт качества: список причин отказа (пусто = черновик принят)."""
    reasons = []
    skill = d / "SKILL.md"
    if not skill.is_file():
        reasons.append("нет SKILL.md")
    else:
        t = skill.read_text(encoding="utf-8")
        fm = re.match(r"---\n(.*?)\n---\n", t, re.S)
        desc = re.search(r'description: "(.*?)"', t, re.S)
        if not fm or f"name: {d.name}" not in t:
            reasons.append("фронтматтер: name не совпадает с папкой")
        if not desc or len(desc.group(1)) > 500:
            reasons.append("description отсутствует или длиннее 500 знаков")
    ch = d / "CHANGELOG.md"
    if not ch.is_file():
        reasons.append("нет CHANGELOG.md")
    else:
        t = ch.read_text(encoding="utf-8")
        if not re.search(r"## \d{4}-\d{2}-\d{2}", t):
            reasons.append("CHANGELOG без даты (когда)")
        if "Что:" not in t:
            reasons.append("CHANGELOG без «Что»")
        if "Почему:" not in t:
            reasons.append("CHANGELOG без «Почему»")
    if not (d / "scripts" / "harness.py").is_file():
        reasons.append("нет scripts/harness.py")
    else:
        base = run_harness(d, False)
        mut = run_harness(d, True)
        if base.returncode != 0:
            reasons.append(f"харнесс черновика: база exit {base.returncode}, нужен 0")
        if mut.returncode != 1:
            reasons.append(f"нет красной мутации: --mutate exit {mut.returncode}, нужен 1")
    return reasons


def main():
    for name in ("draft-good", "draft-no-mutation", "draft-no-changelog"):
        if not (FIX / name / "SKILL.md").is_file():
            print(f"среда не готова: нет фикстуры {name}")
            return 2

    with tempfile.TemporaryDirectory(prefix="sf-harness-") as td:
        good = Path(td) / "draft-good"
        shutil.copytree(FIX / "draft-good", good)
        if MUTATE:
            # Порча: убрать доказательство мутации из копии хорошего черновика -
            # его харнесс перестаёт краснеть под --mutate.
            h = good / "scripts" / "harness.py"
            t = h.read_text(encoding="utf-8")
            h.write_text(t.replace('MUTATE = "--mutate" in sys.argv', "MUTATE = False"),
                         encoding="utf-8")

        # 1. Хороший черновик (красная мутация + CHANGELOG) проходит гейт.
        reasons = gate(good)
        check("gate-good-passes", not reasons)

        # 2. Черновик без красной мутации отклоняется.
        reasons = gate(FIX / "draft-no-mutation")
        check("gate-no-mutation-rejected", any("красной мутации" in r for r in reasons))

        # 3. Черновик без CHANGELOG отклоняется.
        reasons = gate(FIX / "draft-no-changelog")
        check("gate-no-changelog-rejected", any("CHANGELOG" in r for r in reasons))

    # 4. Проза гейта: жёсткие правила и ссылка на extension-creator на месте.
    skill = (HERE / "SKILL.md").read_text(encoding="utf-8")
    low = skill.lower()
    check("gate-prose",
          "extension-creator" in skill
          and "красная мутация" in low
          and "/learn" in skill and "auto-skill" in skill
          and "pin/promote" in skill
          and "не отменя" in low and "нового довода" in low
          and "что/когда/почему" in low
          and (HERE / "references" / "tool-call.md").is_file()
          and (HERE.parent / "project-journal" / "scripts" / "journal_compact.py").is_file())

    # 5. Структура навыка: фронтматтер, описание <= 500, формат Harness, без TODO.
    desc = re.search(r'description: "(.*?)"\n', skill, re.S)
    harness_sec = re.search(r"^## Harness\n(.*?)\Z", skill, re.M | re.S)
    need = ["Доказывает:", "Запуск:", "Ожидание:", "Класс: static", "Мутация:", "Не покрывает:"]
    check("skill-structure",
          "name: skill-forge" in skill
          and bool(desc) and len(desc.group(1)) <= 500
          and bool(harness_sec) and all(s in harness_sec.group(1) for s in need)
          and "TODO" not in skill)

    if MUTATE and not fails:
        check("mutation-not-red", False)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())