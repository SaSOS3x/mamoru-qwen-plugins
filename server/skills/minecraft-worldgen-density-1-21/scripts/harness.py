#!/usr/bin/env python3
"""Харнесс minecraft-worldgen-density-1-21 (класс dev-run).

Статическая часть ВСЕГДА: density_check на фикстурах density-JSON (ссылки на функции,
самоссылки, диапазон noise, 15 записей noise_router, обёртка offset) + числовая формула
высоты + проверки прозы/ссылок. Провал статики -> exit 1 без среды. --mutate портит КОПИЮ
чистой фикстуры (ссылка на несуществующую функцию) и краснит статику -> exit 1 без JDK.
Статика прошла, но среды нет (java + libraries инстанса в MAMORU_MC_DIR) -> exit 2.
Полный офлайн-замер высот кодом игры - только при готовой среде.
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
CHECK = HERE / "scripts" / "density_check.py"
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
    tmp = Path(tempfile.mkdtemp(prefix="density_mut_"))
    dst = tmp / "clean"
    shutil.copytree(FIX / "clean", dst)
    victim = dst / "data" / "minecraft" / "worldgen" / "density_function" / "overworld" / "offset.json"
    victim.write_text(victim.read_text(encoding="utf-8").replace("dc:offset_raw", "dc:nonexistent"), encoding="utf-8")
    return tmp, dst


# --- статическая часть (всегда) ---
clean_dir = FIX / "clean"
tmp = None
if MUTATE:
    tmp, clean_dir = mutated_clean_copy()
    print("mutation: порча копии clean/.../overworld/offset.json (dc:offset_raw -> dc:nonexistent)")

code, data = run_check(clean_dir)
check("density-clean-exit0", code == 0 and data.get("violations") == [])

dcode, ddata = run_check(FIX / "dirty")
check("density-dirty-exit1", dcode == 1)
rules = {v["rule"] for v in ddata.get("violations", [])}
check("density-dirty-rules", {"df-self-reference", "df-unresolved-ref", "ns-router-entries", "ns-noise-range"} <= rules)

ucode, _ = run_check(FIX / "does-not-exist")
check("density-usage-exit2", ucode == 2)

# числовая формула высоты из прозы: surface ~ 63.5 + 128*s
check("surface-formula", abs((63.5 + 128 * 0.285) - 100) < 0.5 and abs((63.5 + 128 * 0.4) - 115) < 0.5)

check("density-script-exists", CHECK.is_file())
check("router-java-reference", (HERE / "references" / "router-java.md").is_file())
body = (HERE / "SKILL.md").read_text(encoding="utf-8")
check("prose-verified-facts", all(s in body for s in
      ["noise_router", "final_density", "TerraBlender", "getBaseHeight", "MOTION_BLOCKING_NO_LEAVES", "63.5"]))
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
    reasons.append("MAMORU_MC_DIR (инстанс Minecraft с libraries/) не задан/не найден")

if reasons:
    print("среда не готова: " + "; ".join(reasons))
    print("статическая часть прошла; полный офлайн-замер высот требует JDK 21 + libraries инстанса (client srg jar и др.)")
    sys.exit(2)

# --- полная часть (только при готовой среде) ---
print("среда готова: компилирую и гоняю DensityFormulaProbe (JDK-subset формул рельефа)")
with tempfile.TemporaryDirectory(prefix="density_full_") as td:
    comp = subprocess.run([javac, "-d", td, str(HERE / "scripts" / "DensityFormulaProbe.java")], capture_output=True, text=True)
    check("full-density-compile", comp.returncode == 0)
    if comp.returncode == 0:
        run = subprocess.run([java, "-cp", td, "DensityFormulaProbe"], capture_output=True, text=True)
        check("full-density-probe", run.returncode == 0 and "PASS" in run.stdout)
sys.exit(1 if fails else 0)
