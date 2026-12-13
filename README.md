# mamoru-qwen-plugins

Система навыков **Mamoru** для **Qwen Code**: навыки живут в MCP-сервере, в Qwen остаётся
один локальный навык-проводник (`mamoru-guide`) и тонкий плагин, ставящийся из Git.
Порт [mamoru-dsh-plugins](https://github.com/SaSOS3x/mamoru-dsh-plugins) (DeepSeek Harness,
19 навыков) → 16 навыков под Qwen + MCP-сервер + плагин. Принцип: проза оставляет суждения,
скрипты забирают детерминизм, каждый навык доказан харнессом с красной мутацией.

## Архитектура

```
Qwen Code (Desktop/CLI/любой MCP-клиент)
  native skill: mamoru-guide (единственный локальный)
  QWEN.md + UserPromptSubmit reminder (таблица триггеров)
        │ tools/call · prompts/get · resources/read
        ▼
MCP server "mamoru" (stdio локально / streamable-http для сети)
  TOOLS: catalog, get_skill, get_reference, run_harness, agents + доменные
  RESOURCES: mamoru://skills, mamoru://skill/<name>, mamoru://ref/<name>/<file>
  PROMPTS: mamoru_<name> → /mamoru_<name>, mamoru_harness
  server/skills/ (16 навыков) = единственный источник правды
  server/agents/ (qwen активный; deepseek, claude — заглушки)
  skills-lab/ (журналы разработки) → tools lab_index/get_lab_journal, mamoru://lab/<name>
```

MCP не авто-триггерит навыки как native → проводник + reminder обязательны.

## Состав

| Навык | Класс харнесса | Назначение |
|---|---|---|
| project-journal | static | многошаговый проект: задачи, дневник, сжатие |
| agent-delegation | static | приёмка/границы/экономика делегирования (дополняет встроенный) |
| skill-forge | static | гейт качества навыков: красная мутация + CHANGELOG |
| test-mutations | static | соглашение о харнессах: проверка ловит обещанное |
| windows-shell | windows | главный shell-навык: cmd.exe, .bat/.cmd, кодировки, коды выхода |
| browse-like-user | external | живые цены/доставка через браузерный MCP |
| readable-docs | static | тексты для людей, отчёт docx |
| kubejs-neoforge-2101 | dev-run | KubeJS 2101: скрипты, Rhino, перенос с 1.20.1 |
| neoforge-mod-configs | static | конфиги модов 1.21.1: какой файл выиграет и почему |
| modpack-port-neoforge | static | порт сборки 1.20.1 Forge → 1.21.1 NeoForge (+1.18.2 reference) |
| lostcities-biome-zones-mixin | dev-run | зоны биомов миксином, полоса без городов |
| minecraft-worldgen-density-1-21 | dev-run | density-функции, TerraBlender, offline-замер |
| tps-optimization-neoforge | static | лаги: spark, причина, отчёт до/после |
| neoforge-dev-experiments | dev-run | автотесты мода в Gradle dev-прогонах |
| neoforge-client-hud | dev-run | клиентский HUD, paths-гейт |
| sinytra-connector-server-patch | dev-run | серверный патч Fabric-мода через Connector |

`session-error-audit` удалён (формат логов DSH отсутствует в Qwen) → `archive/`.
`windows-shell-dsh` слит в `windows-shell`; `port-from-1182-pack` →
`modpack-port-neoforge/references/port-from-1182.md`.

## Установка

Требования: Python 3.11+, `python -m pip install -r requirements.txt`
(**mcp v1**: `mcp[cli]>=1,<2`; в mcp 2.x FastMCP переименован и несовместим).

### Как плагин Qwen (из Git)
```
qwen extensions install <owner>/mamoru-qwen-plugins
```
Плагин несёт `plugin.json`, `mcp.json` (stdio-сервер через `${PLUGIN_ROOT}`),
`skills/mamoru-guide/SKILL.md`. После установки: `/mcp` показывает tools/prompts/resources.

### Вручную (любой MCP-клиент)
```json
{ "mcpServers": { "mamoru": {
  "command": "python",
  "args": ["<путь>/server/main.py"],
  "env": { "MAMORU_SKILLS": "<путь>/server/skills" },
  "timeout": 30000, "trust": false } } }
```

### Reminder-хук (обязателен: Qwen слабо сам вызывает навыки)
Скопируйте `hooks/skill_reminder.json` в `.qwen/skill_reminder.json` проекта и добавьте
в `.qwen/settings.json`:
```json
{ "hooks": { "UserPromptSubmit": [ { "hooks": [
  { "type": "command", "command": "type .qwen\\skill_reminder.json" } ] } ] } }
```
Файл = `hookSpecificOutput.additionalContext` с короткой таблицей триггеров.

## Использование
1. `catalog` → сопоставь задачу с triggers. 2. `get_skill(name)` → следуй телу точно.
3. Доменные tools вместо пересказа прозы: `config_probe`, `kubejs_lint`, `port_check`,
   `quest_lint`, `journal_lint`, `journal_compact`, `spark_summary`, `spark_chains`,
   `check_text`, `check_layout`, `env_probe`, `analyze_batch`.
4. Перед «готово»: `run_harness(skill)` → exit 0; static: `run_harness(skill, mutate=true)`
   → `mutation_red: true`. exit 2 = среда не готова (JDK/Gradle/Minecraft/браузерный MCP).
5. Явно: `/mamoru_<name>` (дефисы→подчёркивания), `@mamoru:skill/<name>`.

Разделение по агентам: `get_skill(name, agent="qwen")` — активный профиль;
`deepseek`/`claude` — заглушки (`status: stub`, тела нет). Список профилей: tool `agents`.

## Журналы: проект и разработка навыков
Две разные системы, обе сохранены:
- **Дневник проекта** (`project-journal`): цикл задачи→проверка плана→шаг→проверка делом→
  запись; 4 типа записей (шаг/план/решение/итог), «проверено/предположение», человек в
  контуре, сжатие `journal_compact.py` (check/compact/verify). Ведётся в среде проекта.
- **Журналы разработки навыков** (`skills-lab/<name>/JOURNAL.md`, в корне репо): из какой
  задачи вырос навык, что пробовали, **какие правки привели к ошибкам, а какие помогли**;
  4 типа записей (анализ/исследование/разработка/тест), проверенное отделено от
  предположений. Ведутся по `skill-forge` (шаг 2), сжимаются тем же `journal_compact.py`
  с `--index-types анализ`. Короткая история правок с причинами — в `CHANGELOG.md` навыка.

Доступ из любого подключённого проекта: `lab_index` → `get_lab_journal(name, archive=true)`,
resources `mamoru://lab/<name>` и `mamoru://lab/<name>/archive`. Читай журнал перед правкой
навыка и при разборе прошлых решений — чтобы не повторять ошибок и не отменять проверенное.

## Соглашение о харнессе
В конце каждого SKILL.md — секция `## Harness` (Доказывает/Запуск/Ожидание/Класс/Мутация/
Не покрывает). Запуск `python scripts/harness.py [--mutate]` из папки навыка:
exit 0 = проверено, 1 = провал, 2 = среда не готова. **Без красной мутации харнесс
не считается харнессом.** CI гоняет только static; windows требует cmd-раннера;
dev-run требует JDK/Gradle/Minecraft; external — браузерный MCP.
Подробности: [docs/CONVENTIONS.md](docs/CONVENTIONS.md).

## Разработка
- Правка навыка: `server/skills/<имя>/SKILL.md` + запись в `CHANGELOG.md` (что/когда/почему).
  Решение с записанной причиной не отменяется без нового довода.
- Перед коммитом: `python check_skills.py` (фронтматтер, следы DSH/Claude, ссылки,
  CHANGELOG, секция Harness, каталог, обвязка плагина, профили агентов).
- После правки фронтматтера: `python refresh_catalog.py` (пересборка catalog.json).
- Smoke-тест сервера: `python tests/smoke_mcp.py [--with-harness]`.
- Повторная миграция из DSH: `python migrate.py <repo_root_dsh> <out_dir>`.

## Безопасность
`trust: false`; path-guard на именах навыков и references (без traversal); subprocess
только list-args, без `shell=True`, cwd = папка навыка; нет arbitrary-exec tool;
HTTP bind 127.0.0.1, Bearer через `MAMORU_TOKEN` (обязателен для не-loopback bind),
HTTPS для remote. Транспорт: `MAMORU_TRANSPORT=streamable-http`, `MAMORU_PORT`.

## Сосуществование со встроенными навыками Qwen
Механика брифинга → встроенный `agent-delegation`; приёмка/границы/экономика → mamoru.
Упаковка → `extension-creator`; гейт качества → mamoru `skill-forge` (не удалять).
Ревью/оркестрация → встроенные `review`/`simplify`/`workflow-*`; доменные проверки → mamoru tools.
