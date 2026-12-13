#!/usr/bin/env python3
"""patch_check - статическая проверка структуры серверного патча Fabric-мода под
Sinytra Connector (ITransformationService/ITransformer, accessor по эразу, GAME-ресурс).

CLI:  python scripts/patch_check.py <dir>
  <dir> - дерево патча: META-INF/services/cpw.mods.modlauncher.api.ITransformationService,
  <prefix>/targets.txt, <prefix>/replacements/<path>.class, <prefix>/game_layer_classes.jar,
  <prefix>/accessor.txt (дескриптор исправленного accessor'а).

Вывод: JSON {"violations":[{"file","line","rule","message"}]}.
Коды: 0 = чисто, 1 = нарушения, 2 = ошибка использования/среды.

Это СТАТИЧЕСкая часть (структура патча по прозе). Полная проверка на копии сервера
(debug.log: сервис в Found transformer services; latest.log: N replacements, без
Mixin apply failed/InvalidAccessor; кэш не изменён; Done + summon; exit_code=0) требует
JDK 21 + сервер/игру и живёт за гейтом среды в scripts/harness.py.
"""
import json
import sys
from pathlib import Path

SERVICE = "META-INF/services/cpw.mods.modlauncher.api.ITransformationService"
CLIENT_MARKERS = ("client/", "screen/", "mixin/client", "Client", "Screen", "Renderer")


def check(root):
    v = []

    def add(file, line, rule, msg):
        v.append({"file": file, "line": line, "rule": rule, "message": msg})

    # service file
    svc = root / SERVICE
    if not svc.is_file() or not svc.read_text(encoding="utf-8", errors="replace").strip():
        add(SERVICE, 0, "service-file", "нет/пуст META-INF/services/...ITransformationService (FML не увидит сервис)")

    # targets.txt и prefix
    targets_files = sorted(root.rglob("targets.txt"))
    if not targets_files:
        add("", 0, "targets-missing", "нет <prefix>/targets.txt")
        return v
    tf = targets_files[0]
    prefix = tf.parent
    rel_t = tf.relative_to(root).as_posix()
    targets = [ln.strip() for ln in tf.read_text(encoding="utf-8", errors="replace").splitlines()
               if ln.strip() and not ln.strip().startswith("#")]
    if not targets:
        add(rel_t, 0, "targets-empty", "targets.txt пуст")

    for i, t in enumerate(targets, 1):
        if any(m in t for m in CLIENT_MARKERS):
            add(rel_t, i, "no-client-classes", "клиентский класс в targets (%s): серверный патч не должен менять client/Screen/Renderer" % t)
        repl = prefix / "replacements" / (t + ".class")
        if not repl.is_file():
            add(rel_t, i, "replacements-complete", "нет replacement для %s (ожидался %s)" % (t, repl.relative_to(root).as_posix()))

    # accessor descriptor (эразур Mob, не Monster)
    acc = prefix / "accessor.txt"
    if not acc.is_file():
        add(prefix.relative_to(root).as_posix() + "/accessor.txt", 0, "accessor-missing",
            "нет accessor.txt с дескриптором исправленного accessor'а")
    else:
        at = acc.read_text(encoding="utf-8", errors="replace")
        rel_a = acc.relative_to(root).as_posix()
        if "monster/Monster" in at:
            add(rel_a, 0, "accessor-descriptor", "accessor всё ещё с Monster; по NeoForge эразур поля mob = Mob")
        if "()Lnet/minecraft/world/entity/Mob;" not in at:
            add(rel_a, 0, "accessor-descriptor", "нет точного дескриптора ()Lnet/minecraft/world/entity/Mob; (проверяй дескриптор, не подстроку Mob)")

    # game layer jar (новые классы отдельным GAME-ресурсом)
    if not (prefix / "game_layer_classes.jar").is_file():
        add(prefix.relative_to(root).as_posix() + "/game_layer_classes.jar", 0, "game-layer-jar",
            "нет game_layer_classes.jar (новые connectorfix-классы должны идти отдельным GAME-ресурсом, не в mapped-jar)")

    v.sort(key=lambda x: (x["file"], x["line"], x["rule"]))
    return v


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"error": "usage: python scripts/patch_check.py <dir>"}))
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
