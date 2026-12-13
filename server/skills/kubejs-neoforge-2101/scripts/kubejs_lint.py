#!/usr/bin/env python3
"""kubejs_lint - статический линтер скриптов KubeJS 2101 (NeoForge 1.21.1).

CLI:  python scripts/kubejs_lint.py <dir>
  <dir> - папка пака/игры. Если внутри есть kubejs/, проверяется она; иначе <dir>
  рекурсивно. Проверяются .js файлы (startup/server/client_scripts) и имена файлов
  ресурсов под kubejs/assets и kubejs/data.

Вывод (stdout): JSON {"violations":[{"file","line","rule","message"}]}.
Коды: 0 = чисто, 1 = есть нарушения, 2 = ошибка использования/среды.

Правила взяты из прозы навыка (crash-таблицы 2101). Это regex-линтер по строкам с
вырезанными комментариями: он НЕ заменяет `node --check` (синтаксис) и офлайн-прогон
на настоящем Rhino (перегрузки/числа). let/const/стрелки/шаблонные строки KubeJS 2101
поддерживает (Rhino 2101.2.8) - они НЕ считаются нарушениями.
"""
import json
import re
import sys
from pathlib import Path

# (rule, regex, message). RegexOptions: ищем в строке без комментариев.
RULES = [
    ("string-valueof", re.compile(r"\bString\s*\.\s*valueOf\s*\("),
     "Rhino выбирает valueOf(char) и возвращает управляющий символ; probing делай через String(x)/Number(String(x))."),
    ("utils-server", re.compile(r"\bUtils\s*\.\s*server\b"),
     "В 2101 нет Utils.server; используй event.server или ServerLifecycleHooks.getCurrentServer()."),
    ("renamed-uuid", re.compile(r"\.\s*(getStringUUID|getUUID)\s*\("),
     "Entity.getStringUUID()/getUUID() переименованы в getStringUuid()/getUuid()."),
    ("hidden-level-call", re.compile(r"\.\s*level\s*\(\s*\)"),
     "entity.level - свойство, а не метод; читай entity.level (без скобок)."),
    ("hidden-hurt", re.compile(r"\.\s*hurt\s*\("),
     "Entity.hurt(source,hp) скрыт; используй entity.damage(hp, source)."),
    ("renamed-damage-source", re.compile(r"\.\s*(getEntity|getDirectEntity|getMsgId)\s*\("),
     "DamageSource.getEntity()/getDirectEntity()/getMsgId() -> source.actual / source.immediate / getType()."),
    ("renamed-persistent-data", re.compile(r"\.\s*getPersistentData\s*\("),
     "Entity.getPersistentData() -> getForgePersistentData(); entity.persistentData - собственные данные KubeJS."),
    ("renamed-rotation", re.compile(r"\.\s*(getYRot|getXRot|getDirection)\s*\("),
     "Entity.getYRot/getXRot/getDirection -> getYaw/getPitch/getHorizontalFacing."),
    ("hidden-entity-method", re.compile(r"\.\s*(teleportTo|spawnAtLocation|getPassengers)\s*\("),
     "Entity.teleportTo/spawnAtLocation/getPassengers скрыты; используй хелперы KubeJS."),
    ("renamed-game-time", re.compile(r"\.\s*getGameTime\s*\("),
     "Level.getGameTime() -> getTime()."),
    ("hidden-dimension-call", re.compile(r"\.\s*dimension\s*\(\s*\)"),
     "level.dimension - свойство (ResourceLocation); вызов dimension() падает. Читай String(level.dimension)."),
    ("hidden-itemstack", re.compile(r"\.\s*(enchant|getEnchantments|getTags)\s*\("),
     "ItemStack.enchant/getEnchantments/getTags скрыты в 2101."),
    ("hidden-getclass", re.compile(r"\.\s*getClass\s*\(\s*\)"),
     "getClass() скрыт от скриптов; используй x instanceof $LoadedClass."),
    ("ambiguous-nightconfig", re.compile(r"\bFileConfig\s*\.\s*(of|builder)\s*\("),
     "FileConfig.of/builder перегружены на Path/File -> ambiguous; выбирай перегрузку по сигнатуре obj['name(types)'](...)."),
    ("nightconfig-get-string", re.compile(r"\bcfg\s*\.\s*get\s*\(\s*['\"]"),
     "NightConfig cfg.get('a.b') из JS возвращает null (Rhino берёт get(List)); используй cfg['get(java.lang.String)']('a.b') или valueMap()."),
    ("forge-tag", re.compile(r"#forge:"),
     "Теги #forge:* заменены на #c:* (c:ingots/iron, c:plates/steel, ...)."),
    ("nbt-playtime", re.compile(r"\.\s*nbt\s*\.\s*playtime\b"),
     "player.nbt.playtime удалён; используй player.stats.getPlayTime() (тики)."),
    ("renamed-ingredient-items", re.compile(r"\.\s*getItems\s*\(\s*\)"),
     "ing.getItems() -> ing.getStackArray() (Cannot find function getItems)."),
    ("create-addon", re.compile(r"\bevent\s*\.\s*recipes\s*\.\s*create\b"),
     "Нет KubeJS Create addon -> event.recipes.create.* undefined; используй event.custom({...}) с Create 6 JSON."),
]

# Запрещённые Java.loadClass классы (kubejs.classfilter.txt build.377).
DENY_PREFIXES = [
    "java.lang.Class", "java.lang.System", "java.lang.Runtime", "java.lang.ProcessBuilder",
    "java.lang.Thread", "java.lang.reflect", "java.io.", "java.nio.", "java.net.",
    "java.util.jar", "java.util.zip", "net.neoforged.fml", "net.minecraft.Util",
    "dev.latvian.mods.kubejs.script", "dev.latvian.mods.kubejs.plugin", "dev.latvian.mods.kubejs.core",
    "sun.", "com.sun.", "io.netty", "org.objectweb.asm", "org.spongepowered.asm", "org.spongepowered.mixin",
]
DENY_RE = re.compile(
    r"Java\s*\.\s*loadClass\s*\(\s*['\"](" + "|".join(re.escape(p) for p in DENY_PREFIXES) + r")"
)
# java.io.Closeable / Serializable разрешены - исключаем их из java.io.
IO_ALLOW_RE = re.compile(r"Java\s*\.\s*loadClass\s*\(\s*['\"]java\.io\.(Closeable|Serializable)['\"]")

RESOURCE_NAME_RE = re.compile(r"[a-z0-9/._-]+")
TOP_DECL_RE = re.compile(r"^(?:const|let|var)\s+([A-Za-z_$][\w$]*)")


def strip_comments(text):
    """Убирает // и /* */ комментарии, сохраняя строковые литералы. Возвращает список строк."""
    out_lines = []
    in_block = False
    for raw in text.splitlines():
        line = []
        i = 0
        quote = None
        n = len(raw)
        while i < n:
            c = raw[i]
            if in_block:
                if c == "*" and i + 1 < n and raw[i + 1] == "/":
                    in_block = False
                    i += 2
                    continue
                i += 1
                continue
            if quote:
                line.append(c)
                if c == "\\" and i + 1 < n:
                    line.append(raw[i + 1])
                    i += 2
                    continue
                if c == quote:
                    quote = None
                i += 1
                continue
            # не в строке и не в блоке
            if c in "'\"`":
                quote = c
                line.append(c)
                i += 1
                continue
            if c == "/" and i + 1 < n and raw[i + 1] == "/":
                break  # остаток строки - комментарий
            if c == "/" and i + 1 < n and raw[i + 1] == "*":
                in_block = True
                i += 2
                continue
            line.append(c)
            i += 1
        out_lines.append("".join(line))
    return out_lines


def script_type(rel):
    parts = rel.replace("\\", "/").split("/")
    for p in parts:
        if p in ("startup_scripts", "server_scripts", "client_scripts"):
            return p
    return "other"


def lint_dir(root):
    violations = []
    js_files = sorted(root.rglob("*.js"))
    # top-level объявления по типу скрипта (общая глобальная область на тип)
    decls = {}
    for f in js_files:
        rel = f.relative_to(root).as_posix()
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            violations.append({"file": rel, "line": 0, "rule": "read-error", "message": str(e)})
            continue
        lines = strip_comments(text)
        st = script_type(rel)
        for idx, line in enumerate(lines, start=1):
            for rule, rx, msg in RULES:
                if rx.search(line):
                    violations.append({"file": rel, "line": idx, "rule": rule, "message": msg})
            m = DENY_RE.search(line)
            if m and not IO_ALLOW_RE.search(line):
                violations.append({"file": rel, "line": idx, "rule": "denied-class",
                                   "message": "Java.loadClass('%s...') запрещён classfilter'ом 2101." % m.group(1)})
            # только необъявленные внутри блока (column 0) top-level имена
            if line[:1] not in (" ", "\t", ""):
                dm = TOP_DECL_RE.match(line)
                if dm:
                    decls.setdefault((st, dm.group(1)), []).append((rel, idx))
    for (st, name), occ in sorted(decls.items()):
        if len(occ) > 1:
            for rel, idx in occ[1:]:
                violations.append({"file": rel, "line": idx, "rule": "duplicate-global",
                                   "message": "top-level '%s' уже объявлен в %s (%s scripts делят одну область); добавь префикс." % (name, occ[0][0], st)})
    # имена ресурсов под assets/data
    for sub in ("assets", "data"):
        base = root / sub
        if base.is_dir():
            for f in sorted(base.rglob("*")):
                if f.is_file():
                    rel = f.relative_to(root).as_posix()
                    if not RESOURCE_NAME_RE.fullmatch(rel):
                        violations.append({"file": rel, "line": 0, "rule": "invalid-resource-name",
                                           "message": "имя файла вне [a-z0-9/._-] -> startup error 'Invalid file name'; пиши lowercase."})
    violations.sort(key=lambda v: (v["file"], v["line"], v["rule"]))
    return violations


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"error": "usage: python scripts/kubejs_lint.py <dir>"}))
        return 2
    target = Path(argv[1])
    if not target.is_dir():
        print(json.dumps({"error": "not a directory: %s" % target}))
        return 2
    root = target / "kubejs" if (target / "kubejs").is_dir() else target
    try:
        violations = lint_dir(root)
    except OSError as e:
        print(json.dumps({"error": str(e)}))
        return 2
    print(json.dumps({"violations": violations}, ensure_ascii=False))
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
