#!/usr/bin/env python3
"""Какой конфиг мода NeoForge 1.21.1 выиграет в папке игры и почему - скрипт навыка neoforge-mod-configs.

Файловая часть логики навыка (без запуска игры): порядок источников конфига, сидинг defaultconfigs,
поиск jar мода по имени/modId (zipfile + tomllib из stdlib), трассировка ключа (--key).

Порядок для одного файла конфига (из прозы навыка, FML 4.0.x / NeoForge 21.1):
  saves/<world>/serverconfig/<f>  (перекрывает, только для SERVER)  >  config/<f>  >
  defaultconfigs/<f>  (только сеет ОТСУТСТВУЮЩИЙ config/<f>, никогда не перекрывает)  >
  значения по умолчанию из ModConfigSpec (код jar).
Читается ровно ОДИН файл-победитель; ключей, которых в нём нет, мод берёт из спеки (не из defaultconfigs).

CLI:
  python scripts/config_probe.py <game_dir> <mod> [--key K]
stdout JSON: {"winner": <путь-строка|null>, "reason": <строка>, "candidates": [...]}
  winner  - путь (относительно game_dir) файла-победителя; null = значения из кода jar / несколько конфигов.
  candidates - по каждому источнику: path, kind (config|defaultconfigs|serverconfig|jar|jar-resource),
            file (идентификатор файла), type (CLIENT|COMMON|SERVER|STARTUP|unknown), exists, wins, loaded, note;
            при --key ещё has_key / key_value.
exit 0 = успех (в т.ч. «мод/файлы не найдены» - это результат, не ошибка); exit 2 = ошибка использования/среды.
"""
import argparse
import json
import sys
import tomllib
import zipfile
from pathlib import Path

# Windows: stdout/stderr по умолчанию cp1251; сервер и харнесс читают UTF-8. Форсируем UTF-8,
# чтобы JSON с русской прозой не ломался (ловушка стыка cmd <-> python, навык windows-shell).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

TYPES = ("client", "common", "server", "startup")
LOADED = {
    "CLIENT": "фаза Config loading, после конструктора мода и RegisterEvent; только клиент",
    "COMMON": "фаза Config loading (как CLIENT); глобально",
    "SERVER": "ServerAboutToStart, прямо перед loadLevel(); в config/ глобально для всех миров, "
              "перекрывается saves/<world>/serverconfig/<f>",
    "STARTUP": "при регистрации мода (конструктор), до startup-скриптов KubeJS",
    "unknown": "зависит от ModConfig.Type в исходнике мода (container.registerConfig)",
}


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def infer_type(rel):
    stem = Path(rel).stem.lower()
    for t in TYPES:
        if stem == t or stem.endswith("-" + t):
            return t.upper()
    return "unknown"


def matches_mod(rel, mod):
    """rel - путь относительно корня конфигов; mod - modid/имя (нижний регистр)."""
    r = rel.replace("\\", "/").lower()
    m = mod.lower()
    return r == m or r.startswith(m + "-") or r.startswith(m + ".") or r.startswith(m + "/")


def read_jar_modids(jar):
    """modId из META-INF/neoforge.mods.toml (или Forge mods.toml) + список toml-ресурсов внутри jar."""
    modids, resources, loader = [], [], None
    try:
        with zipfile.ZipFile(jar) as z:
            names = z.namelist()
            for meta in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml"):
                if meta in names:
                    loader = "neoforge" if meta.endswith("neoforge.mods.toml") else "forge"
                    try:
                        data = tomllib.loads(z.read(meta).decode("utf-8", "replace"))
                        for entry in data.get("mods", []):
                            mid = entry.get("modId")
                            if mid:
                                modids.append(mid)
                    except Exception:
                        pass
                    break
            for n in names:
                if n.lower().endswith(".toml") and not n.startswith("META-INF/"):
                    resources.append(n)
    except Exception:
        pass
    return modids, resources, loader


def find_jars(game, mod):
    jars = []
    mods_dir = game / "mods"
    if mods_dir.is_dir():
        for jar in sorted(mods_dir.glob("*.jar")):
            modids, resources, loader = read_jar_modids(jar)
            name_hit = mod.lower() in jar.name.lower()
            id_hit = any(mid.lower() == mod.lower() for mid in modids)
            if name_hit or id_hit:
                jars.append({"path": jar, "modids": modids, "resources": resources, "loader": loader})
    return jars


def collect_identities(game, mod, jars):
    """Идентификаторы файлов конфига (относительные пути) из config/, defaultconfigs/, saves/*/serverconfig/."""
    ids = set()
    for root in ("config", "defaultconfigs"):
        base = game / root
        if base.is_dir():
            for p in base.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(base).as_posix()
                    if matches_mod(rel, mod):
                        ids.add(rel)
    saves = game / "saves"
    if saves.is_dir():
        for world in sorted(saves.iterdir()):
            sc = world / "serverconfig"
            if sc.is_dir():
                for p in sc.rglob("*"):
                    if p.is_file():
                        rel = p.relative_to(sc).as_posix()
                        if matches_mod(rel, mod):
                            ids.add(rel)
    return sorted(ids)


def lookup_key(data, key):
    """Поиск ключа: точечный путь a.b.c или простое имя (рекурсивно). Возвращает (найден, значение, путь)."""
    if "." in key:
        cur = data
        for part in key.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return False, None, None
        return True, cur, key
    found = []

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                np = f"{path}.{k}" if path else k
                if k == key:
                    found.append((np, v))
                walk(v, np)

    walk(data, "")
    if found:
        return True, found[0][1], found[0][0]
    return False, None, None


def parse_toml(path):
    try:
        with open(path, "rb") as f:
            return tomllib.load(f), None
    except Exception as e:
        return None, f"не разобран TOML ({e.__class__.__name__}); NeoForge исправил бы файл и сделал .bak"


def resolve_identity(game, rel, jars, key):
    typ = infer_type(rel)
    cfg = game / "config" / rel
    dflt = game / "defaultconfigs" / rel
    overrides = []
    saves = game / "saves"
    if saves.is_dir():
        for world in sorted(saves.iterdir()):
            ov = world / "serverconfig" / rel
            if ov.is_file():
                overrides.append(ov)

    candidates = []

    def add(path, kind, note=""):
        relpath = path.relative_to(game).as_posix() if path.is_relative_to(game) else str(path)
        exists = path.is_file()
        c = {"path": relpath, "kind": kind, "file": rel, "type": typ,
             "exists": exists, "wins": False, "loaded": LOADED.get(typ, LOADED["unknown"])}
        if note:
            c["note"] = note
        if key is not None and exists and kind != "jar":
            data, err = parse_toml(path)
            if err:
                c["note"] = (c.get("note", "") + " " + err).strip()
                c["has_key"] = False
            else:
                has, val, kp = lookup_key(data, key)
                c["has_key"] = has
                if has:
                    c["key_value"] = val
                    c["key_path"] = kp
        candidates.append(c)
        return c

    # порядок добавления = порядок приоритета
    ov_cands = [add(ov, "serverconfig", "перекрывает config/ для этого мира (только SERVER)") for ov in overrides]
    cfg_c = add(cfg, "config")
    dflt_c = add(dflt, "defaultconfigs", "сеет config/<f>, только когда config/<f> отсутствует; не перекрывает")
    for j in jars:
        jc = {"path": j["path"].relative_to(game).as_posix(), "kind": "jar", "file": rel, "type": typ,
              "exists": True, "wins": False, "loaded": "значения по умолчанию из ModConfigSpec (код)",
              "modids": j["modids"], "loader": j["loader"],
              "note": "запасной источник: значения по умолчанию из кода, когда нет файла"}
        candidates.append(jc)

    # победитель
    winner = None
    if typ == "SERVER" and overrides:
        winner = ov_cands[0]
        winner["wins"] = True
        if len(overrides) > 1:
            reason = (f"SERVER-конфиг: {len(overrides)} миров перекрывают config/ через serverconfig/; "
                      f"показан первый ({winner['path']}), остальные в candidates")
        else:
            reason = f"SERVER-конфиг: перекрытие мира {winner['path']} > config/{rel}"
    elif cfg_c["exists"]:
        winner = cfg_c
        winner["wins"] = True
        reason = (f"config/{rel} существует и читается; defaultconfigs/ только сеет отсутствующий config/ "
                  f"и никогда не перекрывает существующий")
    elif dflt_c["exists"]:
        winner = dflt_c
        winner["wins"] = True
        reason = (f"config/{rel} отсутствует; FML скопирует defaultconfigs/{rel} в config/{rel} при загрузке "
                  f"(сидинг), затем читает config/")
    else:
        reason = (f"нет config/{rel} и defaultconfigs/{rel}; мод берёт значения по умолчанию из ModConfigSpec (код jar)")

    return {"winner": winner, "reason": reason, "candidates": candidates, "type": typ}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game_dir")
    ap.add_argument("mod")
    ap.add_argument("--key", default=None, help="ключ для трассировки (a.b.c или простое имя)")
    a = ap.parse_args()

    game = Path(a.game_dir)
    if not game.is_dir():
        die(f"game_dir не папка: {game}")
    mod = a.mod.strip()
    if not mod:
        die("пустое имя мода")

    jars = find_jars(game, mod)
    ids = collect_identities(game, mod, jars)

    # jar-ресурсы, не попавшие в файловые идентификаторы, показать отдельно (информационно)
    extra_jar_res = []
    for j in jars:
        for res in j["resources"]:
            if matches_mod(res, mod) and res not in ids:
                extra_jar_res.append((j, res))

    if not ids and not jars:
        out = {"winner": None,
               "reason": f"мод '{mod}' не найден в {game}: нет jar в mods/ и нет файлов в config/ defaultconfigs/",
               "candidates": []}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    if not ids and jars:
        # jar найден, но файлов конфига нет: значения по умолчанию из кода (ModConfigSpec)
        candidates = []
        for j in jars:
            candidates.append({"path": j["path"].relative_to(game).as_posix(), "kind": "jar", "file": None,
                               "type": "unknown", "exists": True, "wins": False,
                               "loaded": "значения по умолчанию из ModConfigSpec (код)",
                               "modids": j["modids"], "loader": j["loader"],
                               "note": "нет config/ и defaultconfigs/; мод использует значения по умолчанию из кода"})
            for res in j["resources"]:
                if matches_mod(res, mod):
                    candidates.append({"path": f"{j['path'].relative_to(game).as_posix()}!/{res}",
                                       "kind": "jar-resource", "file": res, "type": infer_type(res),
                                       "exists": True, "wins": False,
                                       "loaded": "ресурс внутри jar; FML сам не грузит конфиги из jar",
                                       "note": "информационно: значения по умолчанию приходят из кода"})
        key_note = f"; ключ '{a.key}' берётся из значения по умолчанию в коде" if a.key is not None else ""
        out = {"winner": None,
               "reason": f"нет файлов config/ и defaultconfigs/ для '{mod}'; значения по умолчанию из ModConfigSpec (код jar){key_note}",
               "candidates": candidates}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    per_file = [resolve_identity(game, rel, jars, a.key) for rel in ids]

    # трассировка ключа: ключ приходит из файла-победителя, если он там есть; иначе из кода (не из defaultconfigs)
    key_reason = None
    key_winner = None
    if a.key is not None:
        suppliers = []
        for pf in per_file:
            w = pf["winner"]
            if w is not None and w.get("has_key"):
                suppliers.append(w)
        if len(suppliers) == 1:
            key_winner = suppliers[0]
            key_reason = (f"ключ '{a.key}' = {key_winner.get('key_value')!r} из {key_winner['path']} "
                          f"(файл-победитель содержит ключ)")
        elif len(suppliers) > 1:
            key_winner = suppliers[0]
            key_reason = (f"ключ '{a.key}' есть в нескольких конфигах; показан {key_winner['path']}, "
                          f"остальные в candidates")
        else:
            key_reason = (f"ключ '{a.key}' не найден ни в одном файле-победителе; действует значение по умолчанию "
                          f"из ModConfigSpec (defaultconfigs НЕ дополняет отсутствующие ключи существующего config/)")

    if a.key is not None:
        winner = key_winner["path"] if key_winner is not None else None
        reason = key_reason
    elif len(per_file) == 1:
        pf = per_file[0]
        winner = pf["winner"]["path"] if pf["winner"] is not None else None
        reason = pf["reason"]
    else:
        winner = None
        reason = (f"у мода '{mod}' {len(per_file)} конфигов; победитель по каждому файлу - в candidates (wins=true). "
                  + " | ".join(pf["reason"] for pf in per_file))

    candidates = []
    for pf in per_file:
        candidates.extend(pf["candidates"])
    for j, res in extra_jar_res:
        candidates.append({"path": f"{j['path'].relative_to(game).as_posix()}!/{res}", "kind": "jar-resource",
                           "file": res, "type": infer_type(res), "exists": True, "wins": False,
                           "loaded": "ресурс внутри jar; FML сам не грузит конфиги из jar",
                           "note": "информационно: значения по умолчанию приходят из кода, не из этого ресурса"})

    out = {"winner": winner, "reason": reason, "candidates": candidates}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()