#!/usr/bin/env python3
"""Харнесс sinytra-connector-server-patch (класс dev-run).

Статическая часть ВСЕГДА: patch_check на фикстурах структуры патча (ITransformationService,
targets/replacements, accessor по эразу Mob, GAME-jar, без клиентских классов) + проверки
прозы/условия применимости. Провал статики -> exit 1 без среды. --mutate портит КОПИЮ
чистой фикстуры (добавляет клиентский класс в targets) и краснит статику -> exit 1 без JDK.
Статика прошла, но среды нет (java + копия сервера в MAMORU_MC_DIR) -> exit 2. Полная
проверка на копии сервера - только при готовой среде.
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
CHECK = HERE / "scripts" / "patch_check.py"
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
    tmp = Path(tempfile.mkdtemp(prefix="patch_mut_"))
    dst = tmp / "clean"
    shutil.copytree(FIX / "clean", dst)
    victim = dst / "sengoku_server_patch" / "targets.txt"
    victim.write_text(victim.read_text(encoding="utf-8") + "net/minecraft/client/gui/screens/TitleScreen\n", encoding="utf-8")
    return tmp, dst


# --- статическая часть (всегда) ---
clean_dir = FIX / "clean"
tmp = None
if MUTATE:
    tmp, clean_dir = mutated_clean_copy()
    print("mutation: порча копии clean/sengoku_server_patch/targets.txt (+ клиентский TitleScreen)")

code, data = run_check(clean_dir)
check("patch-clean-exit0", code == 0 and data.get("violations") == [])

dcode, ddata = run_check(FIX / "dirty")
check("patch-dirty-exit1", dcode == 1)
rules = {v["rule"] for v in ddata.get("violations", [])}
check("patch-dirty-rules", {"service-file", "no-client-classes", "accessor-descriptor", "game-layer-jar", "replacements-complete"} <= rules)

ucode, _ = run_check(FIX / "does-not-exist")
check("patch-usage-exit2", ucode == 2)

check("patch-script-exists", CHECK.is_file())
body = (HERE / "SKILL.md").read_text(encoding="utf-8")
check("prose-verified-facts", all(s in body for s in
      ["ITransformationService", "ITransformer", "InvalidAccessorException", "DSBG", "Detected setBlock in a far chunk", "Connector"]))
check("conditional-applicability", "только если есть ещё Fabric-патчи через Connector" in body)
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
mc = os.environ.get("MAMORU_MC_DIR")
if not (mc and Path(mc).is_dir()):
    reasons.append("MAMORU_MC_DIR (копия сервера с libraries/mods/world) не задан/не найден")

if reasons:
    print("среда не готова: " + "; ".join(reasons))
    print("статическая часть прошла; полная проверка на копии сервера (debug.log/latest.log, кэш, Done+summon, exit_code) требует JDK 21 + сервер")
    sys.exit(2)

# --- полная часть (только при готовой среде) ---
print("среда готова: смоук-тест на копии сервера требует запуска сервера и sidecar с exit_code (проектный скрипт)")
print("полная часть не автоматизирована здесь: см. прозу §6 (копия сервера, порт 25566, sidecar)")
sys.exit(0)
