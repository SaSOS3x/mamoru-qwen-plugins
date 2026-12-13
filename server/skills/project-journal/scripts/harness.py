#!/usr/bin/env python3
"""Харнесс навыка project-journal (класс static).

Доказывает на фикстурах: journal_compact.py check различает OK/COMPACT по размеру;
compact --dry-run не пишет файлы; compact переносит записи дословно (архив + остаток
равны исходным записям) и строит указатель с архивными «решениями»; verify принимает
сводку с корректными ссылками и отклоняет ссылку на несуществующую запись.

--mutate портит КОПИИ фикстур (ссылка сводки на несуществующую дату; сломанный
заголовок записи) и гоняет те же проверки: они обязаны покраснеть. Свои файлы
навыка не трогаем. Коды: 0 проверено, 1 провал, 2 среда не готова.
"""
import datetime
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
SCRIPT = HERE / "scripts" / "journal_compact.py"
FIXTURE = HERE / "tests" / "fixtures" / "journal_summary.md"
ENTRY = re.compile(r"^## (\d{4}-\d{2}-\d{2}) \|", re.M)

fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def entries_of(text):
    starts = [m.start() for m in ENTRY.finditer(text)]
    return [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]


def big_journal(n=60):
    """Дневник > 400 строк: n записей (задача 8 строк, «решение» 4), каждая 10-я - «решение»."""
    out = ["# Дневник проекта: большая фикстура\n\n"]
    day0 = datetime.date(2026, 10, 1)
    for i in range(n):
        d = (day0 + datetime.timedelta(days=i)).isoformat()
        if i % 10 == 5:
            out.append(f"## {d} | решение | - | Решение {i}\n\n"
                       f"Сделано: выбран вариант {i}.\n"
                       f"Проверка: решение пользователя от {d}.\n\n")
        else:
            out.append(f"## {d} | T{i} | сделано | Задача {i}\n\n"
                       f"Сделано: шаг {i}, результат в step{i}.txt.\n"
                       f"Проверка: python check_step.py {i}, лог step{i}.log.\n"
                       f"Проблемы: нет.\nУрок: проверка делом, не словами.\n"
                       f"Дальше: T{i + 1}.\n\n")
    return "".join(out)


def main():
    if not SCRIPT.is_file():
        print(f"среда не готова: нет {SCRIPT}")
        return 2
    if not FIXTURE.is_file():
        print(f"среда не готова: нет фикстуры {FIXTURE}")
        return 2

    with tempfile.TemporaryDirectory(prefix="pj-harness-") as td:
        tmp = Path(td)
        # Копии фикстур: свои файлы навыка не мутируем.
        small = tmp / "JOURNAL.md"
        shutil.copyfile(FIXTURE, small)
        big = tmp / "big" / "JOURNAL.md"
        big.parent.mkdir()
        big_text = big_journal()
        big.write_text(big_text, encoding="utf-8", newline="\n")
        n_entries = len(entries_of(big_text))

        if MUTATE:
            # Порча 1: ссылка сводки ведёт на несуществующую запись.
            t = small.read_text(encoding="utf-8")
            small.write_text(t.replace("(→ 2026-10-12 | T1 | Парсер)",
                                       "(→ 2026-10-13 | T1 | Парсер)"),
                             encoding="utf-8", newline="\n")
            # Порча 2: заголовок записи без разделителя «|» - запись перестаёт быть записью.
            t = big.read_text(encoding="utf-8")
            broken = re.sub(r"^(## \d{4}-\d{2}-\d{2}) \| (T4 \|)", r"\1 \2",
                            t, count=1, flags=re.M)
            big.write_text(broken, encoding="utf-8", newline="\n")

        # 1. check на малом дневнике: OK, код 0.
        r = run("check", str(small))
        check("check-small-ok", r.returncode == 0 and "OK:" in r.stdout)

        # 2. check на большом дневнике: COMPACT и верное число записей.
        r = run("check", str(big))
        check("check-big-compact", r.returncode == 0 and "COMPACT:" in r.stdout
              and f"{n_entries} entries" in r.stdout)

        # 3. compact --dry-run на копии: план есть, файлы не тронуты.
        before = big.read_bytes()
        r = run("compact", str(big), "--keep", "15", "--dry-run")
        check("compact-dry-run-no-write", r.returncode == 0 and "dry run:" in r.stdout
              and big.read_bytes() == before
              and not (big.parent / "JOURNAL-архив.md").exists())

        # 4. compact взаправду: перенос дословный, указатель с «решениями» на месте.
        r = run("compact", str(big), "--keep", "15")
        arch = big.parent / "JOURNAL-архив.md"
        ok = r.returncode == 0 and arch.is_file()
        if ok:
            orig = entries_of(big_text)
            moved, stay = orig[:-15], orig[-15:]
            arch_text = arch.read_text(encoding="utf-8")
            jour_text = big.read_text(encoding="utf-8")
            ok = (arch_text.endswith("".join(moved))
                  and entries_of(jour_text) == stay
                  and entries_of(arch_text) == moved
                  and "<!-- journal-index:start -->" in jour_text
                  and "<!-- journal-summary:start -->" in jour_text
                  and "| решение | - | Решение 5" in jour_text)
        check("compact-lossless-and-index", ok)

        # 5. verify принимает сводку с корректными ссылками.
        r = run("verify", str(small))
        check("verify-good-summary", r.returncode == 0 and "0 without" in r.stdout)

        # 6. verify отклоняет ссылку на несуществующую запись (грязная фикстура).
        dirty = tmp / "dirty.md"
        dirty.write_text(FIXTURE.read_text(encoding="utf-8")
                         .replace("(→ 2026-10-10 | решение | Кубические планеты)",
                                  "(→ 2026-10-11 | решение | Кубические планеты)"),
                         encoding="utf-8", newline="\n")
        r = run("verify", str(dirty))
        check("verify-dangling-ref-rejected", r.returncode == 1 and "NO SOURCE" in r.stdout)

        # 7. Структура навыка: фронтматтер, секция Harness, ссылки прозы существуют.
        skill = (HERE / "SKILL.md").read_text(encoding="utf-8")
        fm = re.match(r"---\n(.*?)\n---\n", skill, re.S)
        desc = re.search(r'description: "(.*?)"\n', skill, re.S)
        harness_sec = re.search(r"^## Harness\n(.*?)\Z", skill, re.M | re.S)
        need = ["Доказывает:", "Запуск:", "Ожидание:", "Класс: static", "Мутация:", "Не покрывает:"]
        check("skill-structure", bool(fm) and "name: project-journal" in fm.group(1)
              and bool(desc) and len(desc.group(1)) <= 500
              and bool(harness_sec) and all(s in harness_sec.group(1) for s in need)
              and "TODO" not in skill
              and (HERE / "scripts" / "journal_compact.py").is_file())

        if MUTATE and not fails:
            check("mutation-not-red", False)  # мутация обязана покраснить хотя бы одну проверку

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())