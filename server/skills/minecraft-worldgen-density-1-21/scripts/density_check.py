#!/usr/bin/env python3
"""density_check - статическая проверка структуры density-JSON (worldgen Minecraft 1.21.1).

CLI:  python scripts/density_check.py <dir>
  <dir> - корень датапака/мода с data/<ns>/worldgen/... . Проверяются noise_settings и
  density_function: ссылки на функции разрешаются, нет самоссылки под тем же id,
  диапазон noise корректен, noise_router overworld содержит 15 записей, обёртка offset
  использует min/add/mul (сжатие рельефа).

Вывод: JSON {"violations":[{"file","line","rule","message"}]}.
Коды: 0 = чисто, 1 = нарушения, 2 = ошибка использования/среды.

Это СТАТИЧЕСкая часть (структура JSON). Полный офлайн-замер высот кодом игры
(RegistryDataLoader / RandomState / NoiseBasedChunkGenerator.getBaseHeight) требует
JDK 21 + libraries инстанса и живёт за гейтом среды в scripts/harness.py.
"""
import json
import re
import sys
from pathlib import Path

ROUTER_KEYS = [
    "barrier", "fluid_level_floodedness", "fluid_level_spread", "lava", "temperature",
    "vegetation", "continents", "erosion", "depth", "ridges",
    "initial_density_without_jaggedness", "final_density", "vein_toggle", "vein_ridged", "vein_gap",
]
REF_RE = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")


def collect_functions(root):
    ids = {}
    for f in sorted(root.rglob("*.json")):
        parts = f.relative_to(root).as_posix().split("/")
        # data/<ns>/worldgen/density_function/<rest>.json
        if len(parts) >= 5 and parts[0] == "data" and parts[2] == "worldgen" and parts[3] == "density_function":
            ns = parts[1]
            rest = "/".join(parts[4:])[:-5]  # strip .json
            ids["%s:%s" % (ns, rest)] = f
    return ids


def walk_refs(node):
    if isinstance(node, str):
        if REF_RE.match(node):
            yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from walk_refs(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk_refs(v)


def types_in(node):
    out = set()
    if isinstance(node, dict):
        t = node.get("type")
        if isinstance(t, str):
            out.add(t.split(":")[-1])
        for v in node.values():
            out |= types_in(v)
    elif isinstance(node, list):
        for v in node:
            out |= types_in(v)
    return out


def check(root):
    v = []

    def add(file, rule, msg):
        v.append({"file": file, "line": 0, "rule": rule, "message": msg})

    ids = collect_functions(root)
    if not ids:
        add("", "no-functions", "нет data/<ns>/worldgen/density_function/*.json")

    # density_function: ссылки и самоссылки
    for fid, f in sorted(ids.items()):
        rel = f.relative_to(root).as_posix()
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            add(rel, "bad-json", "не парсится: %s" % e)
            continue
        for ref in walk_refs(data):
            if ref == fid:
                add(rel, "df-self-reference", "функция ссылается на себя под тем же id (%s); вынеси raw под другой id" % ref)
            elif not ref.startswith("minecraft:") and ref not in ids:
                add(rel, "df-unresolved-ref", "ссылка %s не разрешается (нет файла функции)" % ref)
        # обёртка offset: сжатие min/add/mul
        if fid.endswith("overworld/offset"):
            ts = types_in(data)
            if not {"min", "add", "mul"} <= ts:
                add(rel, "df-offset-wrapper", "обёртка overworld/offset должна использовать min/add/mul (сжатие рельефа)")

    # noise_settings
    ns_files = [f for f in sorted(root.rglob("*.json"))
                if "worldgen/noise_settings" in f.relative_to(root).as_posix()]
    if not ns_files:
        add("", "no-noise-settings", "нет data/<ns>/worldgen/noise_settings/*.json")
    for f in ns_files:
        rel = f.relative_to(root).as_posix()
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            add(rel, "bad-json", "не парсится: %s" % e)
            continue
        if f.name == "overworld.json":
            router = data.get("noise_router", {})
            missing = [k for k in ROUTER_KEYS if k not in router]
            if missing:
                add(rel, "ns-router-entries", "noise_router overworld: нет записей %s" % ", ".join(missing))
        noise = data.get("noise", {})
        min_y = noise.get("min_y")
        height = noise.get("height")
        sh = noise.get("size_horizontal")
        sv = noise.get("size_vertical")
        if not isinstance(height, (int, float)) or height <= 0:
            add(rel, "ns-noise-range", "noise.height должен быть > 0")
        if not isinstance(min_y, (int, float)):
            add(rel, "ns-noise-range", "noise.min_y должен быть числом")
        if not isinstance(sh, (int, float)) or sh <= 0 or not isinstance(sv, (int, float)) or sv <= 0:
            add(rel, "ns-noise-range", "noise.size_horizontal/size_vertical должны быть > 0")
        if "sea_level" not in data:
            add(rel, "ns-sea-level", "нет sea_level")

    v.sort(key=lambda x: (x["file"], x["rule"]))
    return v


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"error": "usage: python scripts/density_check.py <dir>"}))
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
