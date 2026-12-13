#!/usr/bin/env python3
"""Харнесс навыка windows-shell (класс windows). Только stdlib.

Запуск из папки навыка:
    python scripts/harness.py            # exit 0 = все проверки прошли
    python scripts/harness.py --mutate   # exit 1 = мутация покраснила проверку

Что доказывает:
  * 12 регрессий tests/test_*.py (analyze_batch.py / menuscan.py на фикстурах)
    проходят через sys.executable;
  * слитые скрипты env_probe.py / analyze_batch.py / crlf_edit.py / eol.py /
    classpath_jar.py работают на временных фикстурах (чистых и грязных);
  * задокументированное поведение cmd.exe подтверждается живыми пробами
    через subprocess ["cmd.exe","/d","/c",...]: привязка & к if, rem съедает
    остаток строки, ^ внутри кавычек литерален, поиск метки goto идёт вперёд
    с заворотом, if errorlevel N значит ">= N".

--mutate: копия tests/callfall_regression.cmd портится точечно (метка :orphan
переименовывается, call :orphan становится неопределённым) во временной копии
scripts/+tests/; регрессия test_callfall_regression.py ОБЯЗАНА её поймать
(exit != 0). Если не поймала - FAIL mutation-not-red. Свои файлы навыка не
мутируются.
"""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent   # папка навыка
MUTATE = "--mutate" in sys.argv
fails = []


def check(name, ok, detail=""):
    print(("ok " if ok else "FAIL ") + name + ("" if ok or not detail else f"  [{detail}]"))
    if not ok:
        fails.append(name)


def run_py(script, *args, timeout=180):
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, timeout=timeout)


def run_cmd_file(path, timeout=60):
    return subprocess.run(["cmd.exe", "/d", "/c", str(path)],
                          capture_output=True, text=True, timeout=timeout)


def write_cmd(path, text):
    """Фикстура cmd: CRLF, ASCII, без BOM - как настоящий .cmd."""
    path.write_bytes(text.replace("\n", "\r\n").encode("ascii"))


def out_lines(r):
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]


def regression_suite(root):
    """root содержит scripts/ и tests/. Возвращает {имя_теста: код возврата}."""
    results = {}
    for t in sorted((root / "tests").glob("test_*.py")):
        try:
            r = subprocess.run([sys.executable, str(t)], capture_output=True,
                               text=True, timeout=300)
            results[t.name] = r.returncode
        except subprocess.TimeoutExpired:
            results[t.name] = -999
    return results


def main():
    if sys.platform != "win32":
        print("среда не готова: навык windows-shell требует Windows/cmd.exe")
        return 2
    scripts = HERE / "scripts"
    tests = HERE / "tests"

    # --- 1. Регрессии analyze_batch/menuscan (в --mutate - на испорченной копии) ---
    suite_root = HERE
    tmp = None
    mutated = None
    if MUTATE:
        tmp = Path(tempfile.mkdtemp(prefix="ws_harness_mut_"))
        shutil.copytree(scripts, tmp / "scripts")
        shutil.copytree(tests, tmp / "tests")
        mutated = tmp / "tests" / "callfall_regression.cmd"
        before = mutated.read_bytes()
        anchor = b"\r\n:orphan\r\n"
        if before.count(anchor) != 1:
            check("mutation-applied", False, f"якорь метки встречается {before.count(anchor)} раз, ожидался 1")
        else:
            mutated.write_bytes(before.replace(anchor, b"\r\n:orphan_mut\r\n"))
            check("mutation-applied", mutated.read_bytes() != before)
            r = run_py(scripts / "analyze_batch.py", mutated)
            check("mutation-visible-to-analyzer",
                  r.returncode == 1 and "call-undefined" in r.stdout,
                  f"rc={r.returncode}, анализатор не увидел сломанную метку")
        suite_root = tmp

    results = regression_suite(suite_root)
    check("regression-count", len(results) == 12, f"найдено {len(results)} тестов, ожидалось 12")
    mut_check = "regression-test_callfall_regression (mutated copy)"
    for name, rc in sorted(results.items()):
        if MUTATE and name == "test_callfall_regression.py" and mutated is not None:
            # Та же проверка, но на испорченной копии: ожидаемый FAIL (красная мутация).
            check(mut_check, rc == 0, f"exit {rc}: регрессия поймала порчу метки (ожидаемо при --mutate)")
        else:
            check(f"regression-{name[:-3]}", rc == 0, f"exit {rc}")

    # --- 2. env_probe.py на фикстурах ---
    with tempfile.TemporaryDirectory(prefix="ws_harness_") as td:
        td = Path(td)
        shadow = td / "shadow"
        shadow.mkdir()
        (shadow / "json.py").write_text("# stdlib shadow\n", encoding="ascii")
        (shadow / "struct.py").write_text("# stdlib shadow\n", encoding="ascii")
        r = run_py(scripts / "env_probe.py", shadow)
        check("env-probe-shadow", r.returncode == 0
              and "named like stdlib modules" in r.stdout and "json.py" in r.stdout,
              f"rc={r.returncode}")
        clean = td / "clean"
        clean.mkdir()
        r = run_py(scripts / "env_probe.py", clean)
        check("env-probe-clean", r.returncode == 0
              and "no stdlib-named .py files" in r.stdout, f"rc={r.returncode}")
        r = run_py(scripts / "env_probe.py", td / "no_such_dir")
        check("env-probe-missing-dir", r.returncode == 0
              and "does not exist" in r.stdout, f"rc={r.returncode}")

        # --- 3. analyze_batch.py: чистая и сломанная фикстуры ---
        good = td / "good.cmd"
        write_cmd(good, "@echo off\ncall :work\ngoto :fin\n:work\necho hi\nexit /b 0\n:fin\nexit /b 0\n")
        r = run_py(scripts / "analyze_batch.py", good)
        check("analyze-clean", r.returncode == 0, f"rc={r.returncode}: {r.stdout[-200:]}")
        bad = td / "bad.cmd"
        write_cmd(bad, "@echo off\ngoto :missing\necho never\nexit /b 0\n")
        r = run_py(scripts / "analyze_batch.py", bad)
        check("analyze-broken-goto", r.returncode == 1 and "goto-undefined" in r.stdout,
              f"rc={r.returncode}")

        # --- 4. crlf_edit.py: байты сохраняются, несовпадение отклоняется ---
        victim = td / "victim.cmd"
        original = b"@echo off\r\necho old\r\nexit /b 0\r\n"
        victim.write_bytes(original)
        r = run_py(scripts / "crlf_edit.py", "replace", victim,
                   "--old", "echo old", "--new", "echo new")
        after = victim.read_bytes()
        check("crlf-edit-bytes", r.returncode == 0
              and after == b"@echo off\r\necho new\r\nexit /b 0\r\n",
              f"rc={r.returncode}, bytes={after!r}")
        r = run_py(scripts / "crlf_edit.py", "replace", victim,
                   "--old", "no such text", "--new", "x")
        check("crlf-edit-refuses", r.returncode == 1 and victim.read_bytes() == after,
              f"rc={r.returncode}")

        # --- 5. eol.py: классификация по байтам ---
        crlf_f, lf_f, mixed_f = td / "crlf.txt", td / "lf.txt", td / "mixed.txt"
        crlf_f.write_bytes(b"a\r\nb\r\n")
        lf_f.write_bytes(b"a\nb\n")
        mixed_f.write_bytes(b"a\r\nb\n")
        r1 = run_py(scripts / "eol.py", crlf_f)
        r2 = run_py(scripts / "eol.py", lf_f)
        r3 = run_py(scripts / "eol.py", mixed_f)
        check("eol-classify", r1.returncode == 0 and "-> CRLF" in r1.stdout
              and r2.returncode == 0 and "-> LF" in r2.stdout
              and r3.returncode == 1 and "MIXED" in r3.stdout,
              f"rc={r1.returncode}/{r2.returncode}/{r3.returncode}")

        # --- 6. classpath_jar.py: манифест Class-Path и отказ на missing ---
        j1, j2 = td / "a.jar", td / "b.jar"
        for j in (j1, j2):
            with zipfile.ZipFile(j, "w") as z:
                z.writestr("dummy.txt", "x")
        lst = td / "jars.txt"
        lst.write_text(f"{j1}\n{j2}\n", encoding="ascii")
        out_jar = td / "cp.jar"
        r = run_py(scripts / "classpath_jar.py", out_jar, f"@{lst}")
        manifest = ""
        if out_jar.exists():
            with zipfile.ZipFile(out_jar) as z:
                manifest = z.read("META-INF/MANIFEST.MF").decode("ascii")
        check("classpath-jar-build", r.returncode == 0 and out_jar.exists()
              and "Class-Path:" in manifest
              and j1.resolve().as_uri() in manifest.replace("\r\n ", "")
              and j2.resolve().as_uri() in manifest.replace("\r\n ", ""),
              f"rc={r.returncode}")
        lst_bad = td / "jars_bad.txt"
        lst_bad.write_text(f"{j1}\n{td / 'gone.jar'}\n", encoding="ascii")
        out2 = td / "cp2.jar"
        r = run_py(scripts / "classpath_jar.py", out2, f"@{lst_bad}")
        check("classpath-jar-missing", r.returncode == 1 and not out2.exists(),
              f"rc={r.returncode}")

        # --- 7. Живые пробы cmd.exe (задокументированные ловушки) ---
        p = td / "ifbind.cmd"
        write_cmd(p, "@echo off\nif 1==1 echo YES_A & echo YES_B\n"
                     "if 1==2 echo NO_A & echo NO_B\necho END\n")
        r = run_cmd_file(p)
        check("cmd-if-amp-bind", r.returncode == 0
              and out_lines(r) == ["YES_A", "YES_B", "END"],
              f"rc={r.returncode}, out={out_lines(r)}")

        p = td / "remeats.cmd"
        write_cmd(p, "@echo off\necho a & rem note & echo b\necho c\n"
                     'echo "skip ^(not installed^)"\n')
        r = run_cmd_file(p)
        check("cmd-rem-eats-line", r.returncode == 0
              and out_lines(r) == ["a", "c", '"skip ^(not installed^)"'],
              f"rc={r.returncode}, out={out_lines(r)}")

        p1, p2 = td / "dup1.cmd", td / "dup2.cmd"
        write_cmd(p1, "@echo off\ngoto :dup\n:dup\necho FIRST\ngoto :fin\n"
                      ":dup\necho SECOND\n:fin\necho END\n")
        write_cmd(p2, "@echo off\ngoto :mid\n:dup\necho FIRST\ngoto :fin\n"
                      ":mid\ngoto :dup\n:dup\necho SECOND\n:fin\necho END\n")
        r1, r2 = run_cmd_file(p1), run_cmd_file(p2)
        check("cmd-dup-label-forward-search",
              out_lines(r1) == ["FIRST", "END"] and out_lines(r2) == ["SECOND", "END"],
              f"dup1={out_lines(r1)}, dup2={out_lines(r2)}")

        p = td / "errlvl.cmd"
        write_cmd(p, "@echo off\ncmd /c exit /b 2\nif errorlevel 1 echo GE1\n"
                     "if errorlevel 3 echo GE3\ncmd /c exit /b 0\n"
                     "if errorlevel 1 echo STALE\necho END\n")
        r = run_cmd_file(p)
        check("cmd-errorlevel-ge", r.returncode == 0
              and out_lines(r) == ["GE1", "END"],
              f"rc={r.returncode}, out={out_lines(r)}")

    if tmp is not None:
        shutil.rmtree(tmp, ignore_errors=True)

    if MUTATE:
        if mut_check in fails:
            print("mutation red: регрессия поймала точечную порчу копии фикстуры (ожидаемый FAIL)")
        else:
            check("mutation-not-red", False, "мутация не покраснила ни одну проверку")
    print(f"итог: {'ПРОВАЛ' if fails else 'ПРОВЕРЕНО'} ({len(fails)} FAIL)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())