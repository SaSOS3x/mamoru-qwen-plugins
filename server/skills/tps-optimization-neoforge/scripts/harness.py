#!/usr/bin/env python3
"""Харнесс навыка tps-optimization-neoforge (класс static).

Доказывает: spark_summary.py и spark_chains.py разбирают минимальный spark-профиль (плоский формат full=true)
и дают верные доли/цепочки/атрибуцию по модам; отсутствующий поток останавливает скрипт. Без сети и без игры.
Запуск: python scripts/harness.py [--mutate]   (из папки навыка)
Коды: 0 = проверено; 1 = провал; 2 = среда не готова. --mutate портит дерево вызовов в КОПИИ фикстуры и краснит проверку.
Только stdlib. Фикстура: tests/fixtures/spark_min.json (собрана по формату, который пишут spark_fetch и читают summary/chains).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SUMMARY = HERE / "scripts" / "spark_summary.py"
CHAINS = HERE / "scripts" / "spark_chains.py"
FIXTURE = HERE / "tests" / "fixtures" / "spark_min.json"
MUTATE = "--mutate" in sys.argv
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def run(script, profile, *extra):
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(script), str(profile), *extra],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


def main():
    if not SUMMARY.is_file() or not CHAINS.is_file():
        print("среда не готова: нет scripts/spark_summary.py или scripts/spark_chains.py")
        sys.exit(2)
    if not FIXTURE.is_file():
        print("среда не готова: нет tests/fixtures/spark_min.json")
        sys.exit(2)

    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    th = data["threads"][0]
    # фикстура обязана быть плоским форматом full=true (childrenRefs, а не вложенные children)
    check("fixture-flat-format",
          th["name"] == "Server thread" and "childrenRefs" in th["children"][0]
          and th["childrenRefs"] == [0])

    code, out = run(SUMMARY, FIXTURE, "--thread", "Server thread", "--top", "10")
    check("summary-self-inclusive",
          code == 0 and "80.00%" in out and "getChunkBlocking" in out and "100.00%" in out)
    check("summary-mod-attribution",
          code == 0 and "mymod" in out and "kubejs" in out and "minecraft/java" in out)

    code, out = run(SUMMARY, FIXTURE, "--thread", "Server thread", "--grep", "getChunkBlocking")
    check("summary-grep-callers",
          code == 0 and "<- net.minecraft.server.MinecraftServer.runServer" in out)

    code, out = run(CHAINS, FIXTURE, "--thread", "Server thread", "--match", r"ServerChunkCache\.getChunkBlocking$")
    check("chains-chunk-wait", code == 0 and "80.00%" in out and "runServer" in out)

    code, out = run(CHAINS, FIXTURE, "--thread", "Server thread", "--match", r"ModHandler\.onTick")
    check("chains-mod-handler", code == 0 and "EventHandler.post" in out)

    code, out = run(SUMMARY, FIXTURE, "--thread", "No Such Thread")
    check("summary-missing-thread-stops", code != 0)

    if MUTATE:
        # мутация: копия фикстуры, портим дерево вызовов (childrenRefs корня -> несуществующий индекс)
        root = Path(tempfile.mkdtemp(prefix="sparkmut_"))
        try:
            mut = root / "spark_mut.json"
            shutil.copyfile(FIXTURE, mut)
            d = json.loads(mut.read_text(encoding="utf-8"))
            d["threads"][0]["children"][0]["childrenRefs"] = [99]  # индекс вне списка узлов
            mut.write_text(json.dumps(d), encoding="utf-8")
            code, out = run(SUMMARY, mut, "--thread", "Server thread", "--top", "10")
            ok_before = code == 0 and "80.00%" in out and "getChunkBlocking" in out
            check("summary-self-inclusive (mutated)" if not ok_before else "mutation-not-red", False)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()