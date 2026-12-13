#!/usr/bin/env python3
"""run_all_harnesses.py - приёмка: все 16 харнессов + красные мутации.

Запуск: python tests/run_all_harnesses.py [--only name1,name2]
Ожидания по классам (docs/CONVENTIONS.md):
  static/windows: harness exit 0, --mutate exit 1
  dev-run:        harness exit 0 (среда готова) или 2 (среды нет), --mutate exit 1
  external:       harness exit 0 или 2 (нет браузерного MCP), --mutate exit 1
Печатает таблицу; exit 0 только если все ожидания сошлись.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SK = ROOT / "server" / "skills"
TIMEOUT = 600


def run(skill_dir, mutate):
    args = [sys.executable, str(skill_dir / "scripts" / "harness.py")]
    if mutate:
        args.append("--mutate")
    try:
        r = subprocess.run(args, cwd=skill_dir, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=TIMEOUT)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 2, "", f"timeout {TIMEOUT}s"
    except FileNotFoundError as e:
        return 2, "", str(e)


def expected(cls):
    if cls in ("static", "windows"):
        return {0}, {1}
    return {0, 2}, {1}


def main():
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    cat = json.loads((ROOT / "server" / "catalog.json").read_text(encoding="utf-8"))
    bad = []
    print(f"{'навык':38} {'класс':9} {'exit':>4} {'mutate':>6}  вердикт")
    for e in cat:
        name, cls = e["name"], e["harness_class"]
        if only and name not in only:
            continue
        d = SK / name
        h = d / "scripts" / "harness.py"
        if not h.is_file():
            print(f"{name:38} {cls:9} {'--':>4} {'--':>6}  НЕТ scripts/harness.py")
            bad.append(name)
            continue
        code, out, err = run(d, False)
        mcode, mout, merr = run(d, True)
        ok_codes, ok_mut = expected(cls)
        ok = code in ok_codes and mcode in ok_mut
        verdict = "ok" if ok else "ПРОВАЛ"
        print(f"{name:38} {cls:9} {code:>4} {mcode:>6}  {verdict}")
        if not ok:
            bad.append(name)
            tail = (out + err)[-1500:]
            mtail = (mout + merr)[-1500:]
            print(f"  --- harness stdout/stderr ---\n{tail}\n  --- mutate ---\n{mtail}")
    print(f"\n{len(cat) if not only else len(only)} навыков, провалов: {len(bad)}"
          + (f": {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
