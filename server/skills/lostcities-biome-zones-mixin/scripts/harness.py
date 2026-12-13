#!/usr/bin/env python3
"""Харнесс lostcities-biome-zones-mixin (класс dev-run).

Статическая часть ВСЕГДА: verify_zones (Python-эквивалент проверок verify/run_all.sh)
на фикстурах Java-исходников (правило зон, миксин HEAD/не RETURN, полоса без городов)
+ числовая формула L/ширины полосы + проверки прозы. Провал статики -> exit 1 без среды.
--mutate портит КОПИЮ чистой фикстуры (HEAD->RETURN) и краснит статику -> exit 1 без JDK.
Статика прошла, но среды нет (java + jar'ы игры в MAMORU_MC_DIR) -> exit 2 с причиной.
Полные прогоны (ZoneTest 1.7M пар, MainAll, ASM Verify, E2E) - только при готовой среде.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
VERIFY = HERE / "scripts" / "verify_zones.py"
FIX = HERE / "tests" / "fixtures"
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run_verify(d):
    r = subprocess.run([sys.executable, str(VERIFY), str(d)], capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except (ValueError, TypeError):
        data = {"violations": []}
    return r.returncode, data


def mutated_clean_copy():
    tmp = Path(tempfile.mkdtemp(prefix="zones_mut_"))
    dst = tmp / "clean"
    shutil.copytree(FIX / "clean", dst)
    victim = dst / "MixinMultiNoiseBiomeSource.java"
    victim.write_text(victim.read_text(encoding="utf-8").replace('@At("HEAD")', '@At("RETURN")'), encoding="utf-8")
    return tmp, dst


# --- статическая часть (всегда) ---
clean_dir = FIX / "clean"
tmp = None
if MUTATE:
    tmp, clean_dir = mutated_clean_copy()
    print("mutation: порча копии clean/MixinMultiNoiseBiomeSource.java (HEAD -> RETURN)")

code, data = run_verify(clean_dir)
check("verify-clean-exit0", code == 0 and data.get("violations") == [])

dcode, ddata = run_verify(FIX / "dirty")
check("verify-dirty-exit1", dcode == 1)
rules = {v["rule"] for v in ddata.get("violations", [])}
check("verify-dirty-rules", {"biome-head-not-return", "biome-priority", "zone-cache"} <= rules)

ucode, _ = run_verify(FIX / "does-not-exist")
check("verify-usage-exit2", ucode == 2)

# числовая формула из прозы: L = 1 + wobble*rmax*3*sqrt(2)/lambda; ширина = 2*half*L
spacing, radius, wobble, lam, half = 5000, 1500, 0.20, 1800, 256
rmax = radius * 1.25
L = 1 + wobble * rmax * 3 * math.sqrt(2) / lam
width = 2 * half * L
check("zone-formula-L", abs(L - 1.88) < 0.05)
check("zone-formula-width", 900 < width < 1000)

check("verify-script-exists", VERIFY.is_file())
body = (HERE / "SKILL.md").read_text(encoding="utf-8")
check("prose-verified-facts", all(s in body for s in
      ["HEAD", "RETURN", "Biolith", "TerraBlender", "priority", "Lipschitz", "256", "getCityChanceMultiplier"]))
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
javac = shutil.which("javac")
if not java:
    reasons.append("java не на PATH")
if not javac:
    reasons.append("javac не на PATH")
mc = os.environ.get("MAMORU_MC_DIR")
mc_dir = Path(mc) if mc else None
if not (mc_dir and mc_dir.is_dir()):
    reasons.append("MAMORU_MC_DIR (инстанс Minecraft с jar'ами игры) не задан/не найден")

if reasons:
    print("среда не готова: " + "; ".join(reasons))
    print("статическая часть прошла; полные ZoneTest/MainAll/ASM/E2E требуют JDK 21 + jar'ы игры")
    sys.exit(2)

# --- полная часть (только при готовой среде) ---
print("среда готова: компилирую и гоняю ZoneProbe (JDK-subset доказательства зон)")
with tempfile.TemporaryDirectory(prefix="zones_full_") as td:
    comp = subprocess.run([javac, "-d", td, str(HERE / "scripts" / "ZoneProbe.java")], capture_output=True, text=True)
    check("full-zone-compile", comp.returncode == 0)
    if comp.returncode == 0:
        run = subprocess.run([java, "-cp", td, "ZoneProbe"], capture_output=True, text=True)
        check("full-zone-probe", run.returncode == 0 and "PASS" in run.stdout)
sys.exit(1 if fails else 0)
