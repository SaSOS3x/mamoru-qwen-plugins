#!/usr/bin/env python3
"""experiment_check - статическая проверка фабрики dev-прогонов NeoForge (шаблоны/фикстуры).

CLI:  python scripts/experiment_check.py <dir>
  <dir> - папка проекта/прогона с build.gradle, run-*/options.txt, run-*/server.properties,
  run-*/<experiment>/summary.txt. Проверяются правила из прозы neoforge-dev-experiments:
  run-конфигурация на опыт, настройки папки до первого запуска, итог RESULT.

Вывод: JSON {"violations":[{"file","line","rule","message"}]}.
Коды: 0 = чисто, 1 = нарушения, 2 = ошибка использования/среды.

Это СТАТИЧЕСкая часть (структура шаблонов). Полные Gradle dev-прогоны (gradlew.bat
runMyCheck, мир из кода, тур с RESULT) требуют JDK 21 + Gradle + Minecraft и живут за
гейтом среды в scripts/harness.py.
"""
import json
import re
import sys
from pathlib import Path


def find_one(root, name):
    hits = sorted(root.rglob(name))
    return hits[0] if hits else None


def find_all(root, name):
    return sorted(root.rglob(name))


def line_of(text, needle):
    for i, ln in enumerate(text.splitlines(), 1):
        if needle in ln:
            return i
    return 0


def check(root):
    v = []

    def add(file, line, rule, msg):
        v.append({"file": file, "line": line, "rule": rule, "message": msg})

    # build.gradle
    bg = find_one(root, "build.gradle")
    if bg is None:
        add("", 0, "gradle-missing", "нет build.gradle")
    else:
        rel = bg.relative_to(root).as_posix()
        t = bg.read_text(encoding="utf-8", errors="replace")
        if "neoForge" not in t or "runs" not in t:
            add(rel, 0, "gradle-runs", "нет блока neoForge { runs { ... } }")
        if "client()" not in t and "server()" not in t:
            add(rel, 0, "gradle-runs", "run должен вызывать client() или server()")
        if "systemProperty" not in t or "experiment" not in t:
            add(rel, 0, "gradle-experiment-prop", "нет systemProperty 'mymod.experiment' (мод регистрирует листенеры только по нему)")
        if "gameDirectory" not in t:
            add(rel, 0, "gradle-game-dir", "нет gameDirectory (своя папка на опыт)")
        if "deleteDir" not in t:
            add(rel, 0, "gradle-fresh-world", "нет свежего мира на прогон (doFirst { w.deleteDir() })")
        if "failOnNoDiscoveredTests = false" not in t and "failOnNoDiscoveredTests=false" not in t:
            add(rel, 0, "gradle-test-flag", "Gradle 9: нужен failOnNoDiscoveredTests = false для src/test без JUnit")

    # options.txt
    opts = find_all(root, "options.txt")
    if not opts:
        add("", 0, "options-missing", "нет run-*/options.txt")
    for f in opts:
        rel = f.relative_to(root).as_posix()
        t = f.read_text(encoding="utf-8", errors="replace")
        if "onboardAccessibility:false" not in t:
            add(rel, line_of(t, "onboardAccessibility"), "options-onboard", "onboardAccessibility:false (экран онбординга держит unattended-клиент)")
        if "soundCategory_master:0.0" not in t or "pauseOnLostFocus:false" not in t:
            add(rel, 0, "options-silence", "soundCategory_master:0.0 и pauseOnLostFocus:false (тишина; без фокуса сервер встаёт на паузу)")
        if "enableVsync:false" not in t or "maxFps:260" not in t:
            add(rel, 0, "options-fps", "enableVsync:false и maxFps:260 (FPS не режется vsync/капом)")

    # server.properties
    sps = find_all(root, "server.properties")
    if not sps:
        add("", 0, "server-props-missing", "нет run-*/server.properties")
    for f in sps:
        rel = f.relative_to(root).as_posix()
        t = f.read_text(encoding="utf-8", errors="replace")
        if "max-tick-time=-1" not in t:
            add(rel, line_of(t, "max-tick-time"), "server-watchdog", "max-tick-time=-1 (ванильный watchdog убивает долгий тик через 60 с)")

    # summary.txt
    sums = find_all(root, "summary.txt")
    if not sums:
        add("", 0, "summary-missing", "нет run-*/<experiment>/summary.txt")
    for f in sums:
        rel = f.relative_to(root).as_posix()
        lines = [ln.strip() for ln in f.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        last = lines[-1] if lines else ""
        if not re.fullmatch(r"RESULT PASS|RESULT FAIL \d+", last):
            add(rel, len(lines), "summary-result", "последняя строка summary.txt должна быть RESULT PASS или RESULT FAIL <n>")

    v.sort(key=lambda x: (x["file"], x["line"], x["rule"]))
    return v


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"error": "usage: python scripts/experiment_check.py <dir>"}))
        return 2
    target = Path(argv[1])
    if not target.is_dir():
        print(json.dumps({"error": "not a directory: %s" % target}))
        return 2
    try:
        violations = check(target)
    except OSError as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps({"violations": violations}, ensure_ascii=False))
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
