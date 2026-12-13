#!/usr/bin/env python3
"""verify_zones - статический Python-эквивалент проверок verify/run_all.sh из прозы
навыка lostcities-biome-zones-mixin (правило зон, миксин, полоса без городов).

CLI:  python scripts/verify_zones.py <src_dir>
  <src_dir> - папка с Java-исходниками (фикстуры или реальный mod/src). Проверяются
  .java файлы: чистая функция зон, миксин на MultiNoiseBiomeSource (HEAD, не RETURN),
  миксин на WorldStyle (полоса без городов).

Вывод: JSON {"violations":[{"file","line","rule","message"}]}.
Коды: 0 = чисто, 1 = нарушения, 2 = ошибка использования/среды.

Это СТАТИЧЕСкая часть (структура исходников). Полные прогоны (ZoneTest: Lipschitz на
1.7M пар, MainAll: применение миксинов, ASM Verify, E2E на srg jar) требуют JDK 21 +
jar'ы игры и живут за гейтом среды в scripts/harness.py; здесь они не выполняются.
"""
import json
import re
import sys
from pathlib import Path


def read_sources(root):
    src = {}
    for f in sorted(root.rglob("*.java")):
        src[f.relative_to(root).as_posix()] = f.read_text(encoding="utf-8", errors="replace")
    return src


def find(src, needle):
    return [(n, t) for n, t in src.items() if needle in t]


def line_of(text, needle):
    for i, ln in enumerate(text.splitlines(), 1):
        if needle in ln:
            return i
    return 0


def verify(root):
    src = read_sources(root)
    v = []

    def add(file, line, rule, msg):
        v.append({"file": file, "line": line, "rule": rule, "message": msg})

    if not src:
        add("", 0, "no-sources", "в папке нет .java исходников")
        return v

    biome = find(src, "getNoiseBiome")
    city = find(src, "getCityChanceMultiplier")
    zone = find(src, "class WastelandZones") or find(src, "spacing")

    # --- правило зон (чистая функция seed,x,z) ---
    if not zone:
        add("", 0, "zone-missing", "нет файла зоны (WastelandZones/spacing)")
    else:
        zn, zt = zone[0]
        if "ConcurrentHashMap" not in zt:
            add(zn, 0, "zone-cache", "кэш зоны должен быть ConcurrentHashMap (worker threads)")
        if "ServerAboutToStartEvent" not in zt or "seed" not in zt:
            add(zn, 0, "zone-seed", "seed берётся в ServerAboutToStartEvent через worldGenOptions().seed()")
        if "ServerStoppedEvent" not in zt:
            add(zn, 0, "zone-clear", "кэш очищается в ServerStoppedEvent")
        if "2500" not in zt:
            add(zn, 0, "zone-spawn", "нет исключения spawn (зона ближе 2500 к origin отбрасывается)")
        if not ("wobble" in zt and "lambda" in zt and ("sqrt" in zt or "Lipschitz" in zt)):
            add(zn, 0, "zone-lipschitz", "нет формулы L = 1 + wobble*rmax*3*sqrt(2)/lambda (1-Lipschitz глубина)")

    # --- миксин на источник биомов: HEAD, не RETURN ---
    if not biome:
        add("", 0, "biome-missing", "нет миксина на getNoiseBiome (MultiNoiseBiomeSource)")
    else:
        bn, bt = biome[0]
        if '@At("RETURN")' in bt or "@At(\"RETURN\")" in bt:
            add(bn, line_of(bt, "RETURN"), "biome-head-not-return",
                "getNoiseBiome: @At(\"RETURN\") мёртв в модпаке (Biolith/TerraBlender отменяют на HEAD); нужен HEAD")
        if '@At("HEAD")' not in bt:
            add(bn, 0, "biome-head", "миксин на getNoiseBiome должен быть @At(\"HEAD\")")
        if "cancellable = true" not in bt and "cancellable=true" not in bt:
            add(bn, 0, "biome-cancellable", "инъекция getNoiseBiome должна быть cancellable = true")
        m = re.search(r"priority\s*=\s*(\d+)", bt)
        if not m:
            add(bn, 0, "biome-priority", "нет priority у @Mixin (Biolith 900 / TerraBlender 1000)")
        elif int(m.group(1)) >= 900:
            add(bn, line_of(bt, "priority"), "biome-priority",
                "priority должен быть < 900 (ниже = применяется раньше); сейчас %s" % m.group(1))
        if not ("ThreadLocal" in bt and "inside" in bt and "enter" in bt and "leave" in bt):
            add(bn, 0, "biome-reentry", "нужен guard повторного входа: ThreadLocal + inside/enter/leave (try/finally)")
        if "<< 2" not in bt or "+ 2" not in bt:
            add(bn, 0, "biome-quarts", "координаты QUARTS: block = (q << 2) + 2")

    # --- миксин на WorldStyle: полоса без городов ---
    if not city:
        add("", 0, "city-missing", "нет миксина на getCityChanceMultiplier (WorldStyle)")
    else:
        cn, ct = city[0]
        if "@Pseudo" not in ct:
            add(cn, 0, "city-pseudo", "миксин на WorldStyle должен быть @Pseudo (класс мода, remap = false)")
        if "remap = false" not in ct and "remap=false" not in ct:
            add(cn, 0, "city-remap", "getCityChanceMultiplier: remap = false (имена Mojang/мода)")
        if '@At("RETURN")' not in ct:
            add(cn, 0, "city-return", "полоса: @At(\"RETURN\") cancellable (никто не отменяет на HEAD)")
        if "cancellable = true" not in ct and "cancellable=true" not in ct:
            add(cn, 0, "city-cancellable", "инъекция getCityChanceMultiplier cancellable = true")
        if "0.0F" not in ct:
            add(cn, 0, "city-zero", "в полосе возвращать 0.0F (город не ставится)")
        if "OVERWORLD" not in ct:
            add(cn, 0, "city-overworld", "проверка provider.getType() == Level.OVERWORLD")
        if "<< 4" not in ct or "+ 8" not in ct:
            add(cn, 0, "city-chunk-centre", "центр чанка (chunkX << 4) + 8")

    v.sort(key=lambda x: (x["file"], x["line"], x["rule"]))
    return v


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"error": "usage: python scripts/verify_zones.py <src_dir>"}))
        return 2
    target = Path(argv[1])
    if not target.is_dir():
        print(json.dumps({"error": "not a directory: %s" % target}))
        return 2
    try:
        violations = verify(target)
    except OSError as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps({"violations": violations}, ensure_ascii=False))
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
