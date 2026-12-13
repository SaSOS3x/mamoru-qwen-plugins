#!/usr/bin/env python3
"""Харнесс neoforge-dev-experiments (класс dev-run).

Статическая часть ВСЕГДА: experiment_check на фикстурах фабрики прогонов (build.gradle,
options.txt, server.properties, summary.txt) + проверки прозы/ссылок. Провал статики ->
exit 1 без среды. --mutate портит КОПИЮ чистой фикстуры (убирает pauseOnLostFocus:false)
и краснит статику -> exit 1 без JDK. Статика прошла, но среды нет (java + Gradle +
Minecraft) -> exit 2 с причиной. Полные Gradle dev-прогоны - только при готовой среде.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
CHECK = HERE / "scripts" / "experiment_check.py"
FIX = HERE / "tests" / "fixtures"
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run_check(d):
    r = subprocess.run([sys.executable, str(CHECK), str(d)], capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except (ValueError, TypeError):
        data = {"violations": []}
    return r.returncode, data


def mutated_clean_copy():
    tmp = Path(tempfile.mkdtemp(prefix="exp_mut_"))
    dst = tmp / "clean"
    shutil.copytree(FIX / "clean", dst)
    victim = dst / "run-my-check" / "options.txt"
    victim.write_text(victim.read_text(encoding="utf-8").replace("pauseOnLostFocus:false\n", ""), encoding="utf-8")
    return tmp, dst


# --- статическая часть (всегда) ---
clean_dir = FIX / "clean"
tmp = None
if MUTATE:
    tmp, clean_dir = mutated_clean_copy()
    print("mutation: порча копии clean/run-my-check/options.txt (убран pauseOnLostFocus:false)")

code, data = run_check(clean_dir)
check("experiment-clean-exit0", code == 0 and data.get("violations") == [])

dcode, ddata = run_check(FIX / "dirty")
check("experiment-dirty-exit1", dcode == 1)
rules = {v["rule"] for v in ddata.get("violations", [])}
check("experiment-dirty-rules", {"gradle-fresh-world", "options-silence", "server-watchdog", "summary-result"} <= rules)

ucode, _ = run_check(FIX / "does-not-exist")
check("experiment-usage-exit2", ucode == 2)

check("experiment-script-exists", CHECK.is_file())
check("vanilla-facts-reference", (HERE / "references" / "vanilla-facts.md").is_file())
body = (HERE / "SKILL.md").read_text(encoding="utf-8")
check("prose-verified-facts", all(s in body for s in
      ["RESULT PASS", "RESULT FAIL", "max-tick-time", "pauseOnLostFocus", "ServerTickEvent.Post", "watchdog"]))
check("harness-format", all(s in body for s in
      ["## Harness", "Класс: dev-run", "Запуск: python scripts/harness.py", "Мутация:"]))

if tmp is not None:
    shutil.rmtree(tmp, ignore_errors=True)

if MUTATE and not fails:
    print("FAIL mutation-not-red")
    fails.append("mutation-not-red")

if fails:
    sys.exit(1)

# --- гейт среды ---
reasons = []
java = shutil.which("java")
if not java:
    reasons.append("java не на PATH")
proj = os.environ.get("MAMORU_PROJECT_DIR")
proj_dir = Path(proj) if proj else None
gradle = shutil.which("gradle")
gradlew = (proj_dir / "gradlew.bat") if proj_dir else None
if not (gradle or (gradlew and gradlew.is_file())):
    reasons.append("Gradle не найден (gradle на PATH или gradlew.bat в MAMORU_PROJECT_DIR)")
mc = os.environ.get("MAMORU_MC_DIR")
if not (mc and Path(mc).is_dir()):
    reasons.append("MAMORU_MC_DIR (Minecraft) не задан/не найден")

if reasons:
    print("среда не готова: " + "; ".join(reasons))
    print("статическая часть прошла; полный Gradle dev-прогон (gradlew.bat runMyCheck) требует JDK 21 + Gradle + Minecraft")
    sys.exit(2)

# --- полная часть (только при готовой среде) ---
print("среда готова: запускаю Gradle dev-прогон runMyCheck")
cmd = [str(gradlew), "runMyCheck"] if (gradlew and gradlew.is_file()) else ["gradle", "runMyCheck"]
r = subprocess.run(cmd, cwd=str(proj_dir) if proj_dir else None, capture_output=True, text=True)
check("full-gradle-build", r.returncode == 0)
summary = proj_dir / "run-my-check" / "my-check" / "summary.txt" if proj_dir else None
if summary and summary.is_file():
    lines = [ln.strip() for ln in summary.read_text(encoding="utf-8").splitlines() if ln.strip()]
    check("full-result-line", bool(lines) and lines[-1].startswith("RESULT "))
sys.exit(1 if fails else 0)
