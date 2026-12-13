#!/usr/bin/env python3
"""Харнесс навыка neoforge-mod-configs (класс static).

Доказывает: config_probe.py правильно разрешает победителя конфига (config/ vs defaultconfigs/ vs jar),
сидинг defaultconfigs, трассировку --key и ошибку использования - на фикстурах game_dir, без запуска игры.
Запуск: python scripts/harness.py [--mutate]   (из папки навыка)
Коды: 0 = проверено; 1 = провал; 2 = среда не готова. --mutate краснит проверку (портит КОПИЮ фикстуры).
Только stdlib. Фикстуры собираются во временной папке (jar через zipfile), свои файлы навыка не трогаются.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
PROBE = HERE / "scripts" / "config_probe.py"
MUTATE = "--mutate" in sys.argv
fails = []


def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def make_jar(path, modid="mymod"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/neoforge.mods.toml",
                   f'modLoader="javafml"\n[[mods]]\nmodId="{modid}"\nversion="1.0"\n')


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def run_probe(game, mod="mymod", key=None):
    args = [sys.executable, str(PROBE), str(game), mod]
    if key is not None:
        args += ["--key", key]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        data = json.loads(r.stdout)
    except Exception:
        data = None
    return r.returncode, data


def buildConflict(root):
    g = root / "conflict"
    write(g / "config" / "mymod-common.toml", "[general]\nvalue = 1\n")
    write(g / "defaultconfigs" / "mymod-common.toml", "[general]\nvalue = 2\n")
    make_jar(g / "mods" / "mymod-1.0.jar")
    return g


def buildDefault(root):
    g = root / "default"
    write(g / "defaultconfigs" / "mymod-common.toml", "[general]\nvalue = 2\n")
    make_jar(g / "mods" / "mymod-1.0.jar")
    return g


def buildKeyMiss(root):
    g = root / "keymiss"
    write(g / "config" / "mymod-common.toml", "[general]\nother = 9\n")
    write(g / "defaultconfigs" / "mymod-common.toml", "[general]\nvalue = 2\n")
    make_jar(g / "mods" / "mymod-1.0.jar")
    return g


def buildServer(root):
    g = root / "server"
    write(g / "config" / "mymod-server.toml", "[general]\nvalue = 1\n")
    write(g / "saves" / "w" / "serverconfig" / "mymod-server.toml", "[general]\nvalue = 5\n")
    make_jar(g / "mods" / "mymod-1.0.jar")
    return g


def buildJarOnly(root):
    g = root / "jaronly"
    make_jar(g / "mods" / "mymod-1.0.jar")
    return g


def main():
    if not PROBE.is_file():
        print("среда не готова: нет scripts/config_probe.py")
        sys.exit(2)
    root = Path(tempfile.mkdtemp(prefix="cfgprobe_"))
    try:
        conflict = buildConflict(root)
        default = buildDefault(root)
        keymiss = buildKeyMiss(root)
        server = buildServer(root)
        jaronly = buildJarOnly(root)

        # 1. конфликт config/ vs defaultconfigs/ -> побеждает config/
        code, j = run_probe(conflict)
        check("conflict-config-wins",
              code == 0 and j and j.get("winner") == "config/mymod-common.toml"
              and any(c.get("kind") == "defaultconfigs" and not c.get("wins") for c in j["candidates"]))

        # 2. только defaultconfigs/ -> сидинг (победитель defaultconfigs, config отсутствует)
        code, j = run_probe(default)
        check("defaultconfigs-seeds",
              code == 0 and j and j.get("winner") == "defaultconfigs/mymod-common.toml"
              and "сидинг" in (j.get("reason") or ""))

        # 3. --key: значение из файла-победителя (config=1), не из defaultconfigs(=2)
        code, j = run_probe(conflict, key="general.value")
        check("key-from-winner",
              code == 0 and j and j.get("winner") == "config/mymod-common.toml"
              and any(c.get("kind") == "config" and c.get("key_value") == 1 for c in j["candidates"]))

        # 4. --key: ключа нет в config, но есть в defaultconfigs -> код-дефолт (winner null)
        code, j = run_probe(keymiss, key="general.value")
        check("key-missing-falls-to-code",
              code == 0 and j and j.get("winner") is None
              and "ModConfigSpec" in (j.get("reason") or ""))

        # 5. SERVER: перекрытие мира serverconfig/ > config/
        code, j = run_probe(server)
        check("server-world-override",
              code == 0 and j and j.get("winner") == "saves/w/serverconfig/mymod-server.toml")

        # 6. только jar -> значения из кода, winner null, есть jar-кандидат
        code, j = run_probe(jaronly)
        check("jar-only-code-defaults",
              code == 0 and j and j.get("winner") is None
              and any(c.get("kind") == "jar" for c in j["candidates"]))

        # 7. ошибка использования: несуществующая папка -> exit 2
        code, j = run_probe(root / "does-not-exist")
        check("usage-error-exit2", code == 2)

        if MUTATE:
            # Мутация: копия конфликтной фикстуры, удаляем config/ -> победитель обязан смениться
            # на defaultconfigs. Прежняя проверка (conflict-config-wins) на копии краснеет.
            mut = root / "mutant"
            shutil.copytree(conflict, mut)
            (mut / "config" / "mymod-common.toml").unlink()
            code, j = run_probe(mut)
            still_config = code == 0 and j and j.get("winner") == "config/mymod-common.toml"
            if still_config:
                check("mutation-not-red", False)  # мутация не изменила результат -> проверка слепая
            else:
                # желаемое: проверка победителя на испорченной копии краснеет
                check("conflict-config-winner (mutated)", False)
    finally:
        shutil.rmtree(root, ignore_errors=True)

    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()