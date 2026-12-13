#!/usr/bin/env python3
"""Харнесс навыка modpack-port-neoforge (класс static).

Доказывает: port_check.py и quest_lint.py ловят правила порта 1.20.1 Forge -> 1.21.1 NeoForge на фикстурах
(чистая -> exit 0, грязная -> exit 1 с нужными rule, ошибка использования -> exit 2), без запуска игры.
Запуск: python scripts/harness.py [--mutate]   (из папки навыка)
Коды: 0 = проверено; 1 = провал; 2 = среда не готова. --mutate портит КОПИЮ чистой фикстуры и краснит проверку.
Только stdlib; фикстуры во временной папке, свои файлы навыка не трогаются.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
PORT = HERE / "scripts" / "port_check.py"
QUEST = HERE / "scripts" / "quest_lint.py"
MUTATE = "--mutate" in sys.argv
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def w(p, t):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8")


def run(script, d):
    r = subprocess.run([sys.executable, str(script), str(d)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    try:
        j = json.loads(r.stdout)
    except Exception:
        j = None
    return r.returncode, j


def port_clean(g):
    w(g / "data/pack/loot_table/chests/x.json",
      '{"type":"minecraft:loot_table","pools":[{"entries":[{"type":"minecraft:item","name":"minecraft:iron_ingot"}]}]}')
    w(g / "data/pack/tags/item/ores.json", '{"values":["minecraft:iron_ingot"]}')
    w(g / "kubejs/server_scripts/x.js", 'ServerEvents.recipes(e => { e.shaped("minecraft:stick", ["c:ores"]) })')
    w(g / "config/mymod-common.toml", "[general]\nvalue = 1\n")
    return g


def port_dirty(g):
    w(g / "kubejs/server_scripts/old.js", "onForgeEvent('net.minecraftforge.event.entity.living.LivingEvent', e => {})")
    w(g / "data/pack/loot_tables/chests/y.json",
      '{"functions":[{"function":"minecraft:set_nbt","tag":"{}"},{"function":"minecraft:looting_enchant"}]}')
    w(g / "data/pack/tags/blocks/ores.json", '{"values":["forge:ores"]}')
    w(g / "data/pack/recipe/z.json", '{"result":{"id":"zombie_extreme:devastated"},"StoredEnchantments":[]}')
    return g


def quest_clean(g):
    w(g / "config/ftbquests/quests/chapter.snbt",
      '{\n\tid: "0000000000000001"\n\ttitle: "Chapter 1"\n\tquests: [{\n\t\tid: "0000000000000002"\n'
      '\t\ttitle: "Get iron and steel"\n\t\ttasks: [{ item: { id: "minecraft:iron_ingot", '
      'components: { "minecraft:custom_data": {} } } }]\n\t}]\n}')
    return g


def quest_dirty(g):
    w(g / "config/ftbquests/quests/bad.snbt",
      '{\n\tid: "8000000000000001"\n\ttitle: "Grenades & C4"\n\tquests: [{\n\t\tid: "FFFFFFFFFFFFFFFF"\n'
      '\t\ttasks: [{ item: { id: "kubejs:gear", tag: { Damage: 0 } } }]\n'
      '\t\trewards: [{ item: { id: "itemfilters:tag" } }]\n\t}]\n}')
    return g


def rules(j):
    return {v["rule"] for v in (j or {}).get("violations", [])}


def main():
    if not PORT.is_file() or not QUEST.is_file():
        print("среда не готова: нет scripts/port_check.py или scripts/quest_lint.py")
        sys.exit(2)
    root = Path(tempfile.mkdtemp(prefix="portlint_"))
    try:
        pc = port_clean(root / "pc")
        pd = port_dirty(root / "pd")
        qc = quest_clean(root / "qc")
        qd = quest_dirty(root / "qd")

        code, j = run(PORT, pc)
        check("port-clean-exit0", code == 0 and j and j.get("violations") == [])

        code, j = run(PORT, pd)
        need = {"forge-import", "forge-onevent", "forge-tag-ns", "plural-data-folder",
                "set-nbt", "looting-enchant", "stored-enchantments", "zombie-extreme-old"}
        check("port-dirty-rules", code == 1 and need <= rules(j))

        code, j = run(QUEST, qc)
        check("quest-clean-exit0", code == 0 and j and j.get("violations") == [])

        code, j = run(QUEST, qd)
        needq = {"quest-id-top-bit", "quest-text-format", "quest-legacy-tag", "quest-kubejs-ns", "quest-itemfilters"}
        check("quest-dirty-rules", code == 1 and needq <= rules(j))

        # форма JSON violations
        code, j = run(PORT, pd)
        v0 = (j or {}).get("violations", [{}])[0]
        check("violation-shape", code == 1 and {"file", "line", "rule", "message"} <= set(v0))

        check("port-usage-exit2", run(PORT, root / "nope")[0] == 2)
        check("quest-usage-exit2", run(QUEST, root / "nope")[0] == 2)

        if MUTATE:
            # мутация 1: копия чистой port-фикстуры + остаток Forge -> проверка чистоты краснеет
            m1 = root / "mut_port"
            shutil.copytree(pc, m1)
            w(m1 / "kubejs/server_scripts/x.js",
              "importClass(net.minecraftforge.event.entity.living.LivingEvent)")
            code, _ = run(PORT, m1)
            check("port-clean-exit0 (mutated)" if code != 0 else "mutation-not-red", False)

            # мутация 2: копия чистой quest-фикстуры, id со старшим битом -> проверка чистоты краснеет
            m2 = root / "mut_quest"
            shutil.copytree(qc, m2)
            f = m2 / "config/ftbquests/quests/chapter.snbt"
            f.write_text(f.read_text(encoding="utf-8").replace("0000000000000001", "8000000000000001"),
                         encoding="utf-8")
            code, _ = run(QUEST, m2)
            check("quest-clean-exit0 (mutated)" if code != 0 else "mutation-not-red", False)
    finally:
        shutil.rmtree(root, ignore_errors=True)

    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()