#!/usr/bin/env python3
"""Харнесс kubejs-neoforge-2101 (класс dev-run).

Статическая часть гоняется ВСЕГДА: kubejs_lint на чистых/грязных фикстурах + проверки
прозы/структуры. Провал статики -> exit 1 даже без среды. --mutate портит КОПИЮ чистой
фикстуры и краснит статику -> exit 1 и без JDK. Если статика прошла, но среды нет
(java + инстанс Minecraft с mods/rhino-*.jar) -> exit 2 с причиной. Полная часть
(офлайн-прогон на настоящем Rhino) - только при готовой среде.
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
LINT = HERE / "scripts" / "kubejs_lint.py"
FIX = HERE / "tests" / "fixtures"
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run_lint(d):
    r = subprocess.run([sys.executable, str(LINT), str(d)], capture_output=True, text=True)
    try:
        data = json.loads(r.stdout)
    except (ValueError, TypeError):
        data = {"violations": [], "_raw": r.stdout}
    return r.returncode, data


def mutated_clean_copy():
    """Копия чистой фикстуры с точечной порчей: добавляем переименованный метод."""
    tmp = Path(tempfile.mkdtemp(prefix="kubejs_mut_"))
    dst = tmp / "clean"
    shutil.copytree(FIX / "clean", dst)
    victim = dst / "kubejs" / "startup_scripts" / "dc_items.js"
    victim.write_text(victim.read_text(encoding="utf-8") + "\nlet bad = entity.getUUID()\n", encoding="utf-8")
    return tmp, dst


# --- статическая часть (всегда) ---
clean_dir = FIX / "clean"
tmp = None
if MUTATE:
    tmp, clean_dir = mutated_clean_copy()
    print("mutation: порча копии clean/kubejs/startup_scripts/dc_items.js (+ entity.getUUID())")

code, data = run_lint(clean_dir)
check("lint-clean-exit0", code == 0 and data.get("violations") == [])

dcode, ddata = run_lint(FIX / "dirty")
check("lint-dirty-exit1", dcode == 1)
rules = {v["rule"] for v in ddata.get("violations", [])}
expected = {"renamed-uuid", "utils-server", "forge-tag", "denied-class",
            "create-addon", "invalid-resource-name", "hidden-dimension-call",
            "string-valueof", "renamed-ingredient-items", "nbt-playtime"}
check("lint-dirty-rules", expected <= rules)
check("lint-duplicate-global", "duplicate-global" in rules)

ucode, _ = run_lint(FIX / "does-not-exist")
check("lint-usage-exit2", ucode == 2)

check("lint-script-exists", LINT.is_file())
body = (HERE / "SKILL.md").read_text(encoding="utf-8")
check("prose-verified-facts", all(s in body for s in
      ["getStringUuid", "getForgePersistentData", "Utils.server", "2101", "dimension"]))
check("harness-format", all(s in body for s in
      ["## Harness", "Класс: dev-run", "Запуск: python scripts/harness.py", "Мутация:"]))

if tmp is not None:
    shutil.rmtree(tmp, ignore_errors=True)

if MUTATE and not fails:
    print("FAIL mutation-not-red")
    fails.append("mutation-not-red")

if fails:
    sys.exit(1)

# --- гейт среды (полная часть) ---
reasons = []
java = shutil.which("java")
if not java:
    reasons.append("java не на PATH")
mc = os.environ.get("MAMORU_MC_DIR")
mc_dir = Path(mc) if mc else None
if not (mc_dir and mc_dir.is_dir()):
    reasons.append("MAMORU_MC_DIR (инстанс Minecraft) не задан/не найден")
rhino = None
if mc_dir and (mc_dir / "mods").is_dir():
    rhino = next(iter(sorted((mc_dir / "mods").glob("rhino-*.jar"))), None)
if mc_dir and rhino is None:
    reasons.append("в MAMORU_MC_DIR/mods нет rhino-*.jar")

if reasons:
    print("среда не готова: " + "; ".join(reasons))
    print("статическая часть прошла; полный офлайн-прогон на Rhino требует JDK 21 + Rhino jar инстанса")
    sys.exit(2)

# --- полная часть (только при готовой среде) ---
print("среда готова: java + Rhino jar найден; компилирую и гоняю RhinoProbe")
with tempfile.TemporaryDirectory(prefix="kubejs_full_") as td:
    td = Path(td)
    cp = subprocess.run([java, "-version"], capture_output=True, text=True)
    javac = shutil.which("javac")
    if not javac:
        print("FAIL full-javac (javac не на PATH)")
        sys.exit(1)
    comp = subprocess.run([javac, "-cp", str(rhino), "-d", str(td), str(HERE / "scripts" / "RhinoProbe.java")],
                          capture_output=True, text=True)
    check("full-rhino-compile", comp.returncode == 0)
    if comp.returncode == 0:
        run = subprocess.run([java, "-cp", str(td) + os.pathsep + str(rhino), "RhinoProbe"],
                             capture_output=True, text=True)
        check("full-rhino-probe", run.returncode == 0 and "PROBE_OK" in run.stdout)
sys.exit(1 if fails else 0)
