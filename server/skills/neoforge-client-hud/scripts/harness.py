#!/usr/bin/env python3
"""Харнесс neoforge-client-hud (класс dev-run).

Статическая часть ВСЕГДА: paths-гейт (навык активируется только на клиентских путях
рендера) на фикстурах путей + проверки прозы/фронтматтера. Провал статики -> exit 1 без
среды. --mutate портит КОПИЮ фикстуры положительных путей (client->server) и краснит
статику -> exit 1 без JDK. Статика прошла, но среды нет (java + Gradle + Minecraft) ->
exit 2. Полные проверки HUD в dev-клиенте - только при готовой среде.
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
GATE = HERE / "scripts" / "paths_gate.py"
FIX = HERE / "tests" / "fixtures"
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run_gate(f):
    r = subprocess.run([sys.executable, str(GATE), str(f)], capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except (ValueError, TypeError):
        data = {"results": []}
    return r.returncode, data.get("results", [])


def mutated_positive_copy():
    tmp = Path(tempfile.mkdtemp(prefix="hud_mut_"))
    dst = tmp / "paths_positive.txt"
    text = (FIX / "paths_positive.txt").read_text(encoding="utf-8")
    dst.write_text(text.replace("client/hud/HudOverlay.java", "server/hud/HudOverlay.java"), encoding="utf-8")
    return tmp, dst


# --- статическая часть (всегда) ---
pos_file = FIX / "paths_positive.txt"
tmp = None
if MUTATE:
    tmp, pos_file = mutated_positive_copy()
    print("mutation: порча копии paths_positive.txt (client/hud -> server/hud)")

_, pos = run_gate(pos_file)
check("paths-positive-all-match", bool(pos) and all(r["match"] for r in pos))

_, neg = run_gate(FIX / "paths_negative.txt")
check("paths-negative-none-match", bool(neg) and all(not r["match"] for r in neg))

check("paths-gate-exists", GATE.is_file())
body = (HERE / "SKILL.md").read_text(encoding="utf-8")
check("prose-verified-facts", all(s in body for s in
      ["ModConfig.Type.CLIENT", "SPEC.save()", "getGuiScale", "setData", "2/guiScale"]))
check("frontmatter-paths", "paths:" in body and "client" in body.split("---")[1])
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
if not shutil.which("java"):
    reasons.append("java не на PATH")
proj = os.environ.get("MAMORU_PROJECT_DIR")
proj_dir = Path(proj) if proj else None
gradlew = (proj_dir / "gradlew.bat") if proj_dir else None
if not (shutil.which("gradle") or (gradlew and gradlew.is_file())):
    reasons.append("Gradle не найден (gradle на PATH или gradlew.bat в MAMORU_PROJECT_DIR)")
mc = os.environ.get("MAMORU_MC_DIR")
if not (mc and Path(mc).is_dir()):
    reasons.append("MAMORU_MC_DIR (Minecraft) не задан/не найден")

if reasons:
    print("среда не готова: " + "; ".join(reasons))
    print("статическая часть прошла; полные проверки HUD (скриншоты x2/x3, четыре угла, sync) требуют JDK 21 + Gradle + dev-клиент Minecraft")
    sys.exit(2)

# --- полная часть (только при готовой среде) ---
print("среда готова: запускаю dev-клиентскую проверку HUD (runLimbCheck)")
cmd = [str(gradlew), "runLimbCheck"] if (gradlew and gradlew.is_file()) else ["gradle", "runLimbCheck"]
r = subprocess.run(cmd, cwd=str(proj_dir) if proj_dir else None, capture_output=True, text=True)
check("full-hud-devrun", r.returncode == 0)
sys.exit(1 if fails else 0)
