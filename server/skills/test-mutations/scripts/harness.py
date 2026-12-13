#!/usr/bin/env python3
"""Харнесс навыка test-mutations (класс static): демонстрация принципа на фикстурном чекере.

Доказывает: вооружённая проверка (check_unique.py, названная проверка unique-dedup)
ловит обещанный дефект - мутация дедупликации краснит именно её; база на неизменённом
коде зелёная; образец замены встречается ровно 1 раз; исходник восстанавливается
побайтно и без метки MUTATION; слепая проверка (check_selfcompare.py, сравнение сам
с собой, признак 7) под той же мутацией остаётся зелёной и опознаётся как слепая.

--mutate применяет мутацию к КОПИИ проверяемого кода ДО базового прогона: база
обязана покраснеть. Свои файлы навыка не трогаем. Коды: 0 проверено, 1 провал,
2 среда не готова.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
FIX = HERE / "tests" / "fixtures"
SAMPLE = "list(dict.fromkeys(items))"

fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run_checker(checker, sample_path):
    return subprocess.run([sys.executable, str(FIX / checker), str(sample_path)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def mutated(text):
    return text.replace(SAMPLE, "list(items)  # MUTATION", 1)


def main():
    for f in ("sample.py", "check_unique.py", "check_selfcompare.py"):
        if not (FIX / f).is_file():
            print(f"среда не готова: нет фикстуры {f}")
            return 2
    original = (FIX / "sample.py").read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="tm-harness-") as td:
        tmp = Path(td)
        clean = tmp / "sample_clean.py"
        clean.write_text(original, encoding="utf-8")

        # 1. База: проверка на неизменённом коде зелёная.
        # --mutate: мутация применяется к копии ДО базы - база обязана покраснеть.
        base_sample = clean
        if MUTATE:
            base_sample = tmp / "sample_base_mutated.py"
            base_sample.write_text(mutated(original), encoding="utf-8")
        r = run_checker("check_unique.py", base_sample)
        check("base-green", r.returncode == 0 and "unique-dedup: ok" in r.stdout)

        # 2. Вооружённая проверка ловит обещанное: мутация краснит названную проверку.
        bad = tmp / "sample_mutated.py"
        bad.write_text(mutated(original), encoding="utf-8")
        r = run_checker("check_unique.py", bad)
        check("armed-check-catches-defect", r.returncode == 1 and "unique-dedup: FAIL" in r.stdout)

        # 3. Дисциплина серии: образец ровно 1 раз, мутация, прогон, восстановление
        #    в finally, исходник побайтно равен снимку и без MUTATION.
        work = tmp / "sample_work.py"
        work.write_text(original, encoding="utf-8")
        snapshot = work.read_bytes()
        discipline = original.count(SAMPLE) == 1
        try:
            work.write_text(mutated(original), encoding="utf-8")
            r = run_checker("check_unique.py", work)
            discipline = discipline and r.returncode == 1
        finally:
            work.write_bytes(snapshot)
        discipline = (discipline and work.read_bytes() == snapshot
                      and "MUTATION" not in work.read_text(encoding="utf-8"))
        check("series-discipline-restore", discipline)

        # 4. Слепая проверка (признак 7): под той же мутацией остаётся зелёной,
        #    тогда как вооружённая краснеет - слепота опознана.
        blind = run_checker("check_selfcompare.py", bad)
        armed = run_checker("check_unique.py", bad)
        check("blind-check-detected", blind.returncode == 0 and armed.returncode == 1)

    # 5. Структура навыка и основа соглашения: красная мутация обязательна.
    skill = (HERE / "SKILL.md").read_text(encoding="utf-8")
    desc = re.search(r'description: "(.*?)"\n', skill, re.S)
    harness_sec = re.search(r"^## Harness\n(.*?)\Z", skill, re.M | re.S)
    need = ["Доказывает:", "Запуск:", "Ожидание:", "Класс: static", "Мутация:", "Не покрывает:"]
    check("skill-structure",
          "name: test-mutations" in skill
          and bool(desc) and len(desc.group(1)) <= 500
          and bool(harness_sec) and all(s in harness_sec.group(1) for s in need)
          and "без красной мутации" in skill.lower()
          and "TODO" not in skill)

    if MUTATE and not fails:
        check("mutation-not-red", False)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())