# Соглашение о переработке навыков под Qwen (контракт для исполнителей)

Источник правды по задаче — ТЗ пользователя (`user_input/Qwen_markdown_20261213_kf3b2yj7v.md`).
Этот документ — рабочий контракт для правки навыков в `server/skills/<name>/`.

## Раскладка и метаданные
- Навык = папка `server/skills/<name>/` с `SKILL.md`, `CHANGELOG.md`, опционально
  `scripts/`, `references/`, `tests/`.
- Фронтматтер: `name` (kebab-case, совпадает с папкой), `description` одной строкой ≤500
  знаков, триггеры в начале описания. Поле `paths` (список glob) — если задано миграцией.
- Язык прозы — русский, как в исходнике. Технические идентификаторы не переводить.
- У каждого навыка в конце SKILL.md — секция `## Harness` ТОЧНО в формате:

```
## Harness
Доказывает: <1 строка>
Запуск: python scripts/harness.py [--mutate]   (из папки навыка)
Ожидание: exit 0 = проверено; exit 1 = провал; exit 2 = среда не готова
Класс: static | windows | dev-run | external
Мутация: --mutate обязан покраснить хотя бы одну проверку
Не покрывает: <честные границы>
```

## Замена DSH → Qwen в прозе
- `pwsh` / Windows PowerShell 5.1 как оболочка → `run_shell_command`, оболочка **cmd.exe**
  на Windows (`bash -c` на других ОС). PowerShell остаётся только как вызываемая программа
  (`powershell -NoProfile -Command ...` из cmd), ловушки стыка cmd↔PowerShell сохранять.
- `read/write/edit/grep/glob` → `read_file/write_file/edit/grep_search/glob`.
- `subagent`/`subagent_fork` → `agent` (subagent_type / fork); `send_message` остаётся;
  `workflow` остаётся; `todo_write` → `task_create`/`task_update`;
  `ask_user_question`, `web_search`, `web_fetch` остаются.
- Загрузка навыка `skill <name>` / `/имя` → `get_skill(name)` MCP-сервера mamoru,
  `/mamoru_<name>` (дефисы→подчёркивания), `@mamoru:skill/<name>`.
- `AGENTS.md` → `QWEN.md`. Журналы сессий DSH (`session.v4.jsonl.zstd`) не существуют в Qwen —
  упоминания убирать (навык session-error-audit уже в archive/).
- Модели: таблицы `deepseek-flash`/`deepseek-v4-pro` + effort (`off/low/high/max`) заменить
  принципом «готовый путь → быстрая/дешёвая модель; нет пути и ошибку трудно заметить →
  сильная», в Qwen: `model: fast` / `authType:modelId`; **effort не поддержан**.
  Старые цифры замеров сохранять как историю с подписью «не перемерялось в Qwen».
- Скрипты вызываются относительно папки навыка: `python scripts/<file>.py ...`
  (сервер передаёт `base_dir` в get_skill; cwd харнесса = папка навыка).
  Никаких `CLAUDE_SKILL_DIR`, `$DSH_HOME`, абсолютных машинных путей.
- Встроенные навыки Qwen не дублировать: механика брифинга → встроенный agent-delegation;
  упаковка расширений → extension-creator; ревью/оркестрация → review/simplify/workflow-*.
  mamoru добавляет приёмку, верификацию, экономику, доменные инструменты.

## Харнессы (scripts/harness.py)
- Запуск: `python scripts/harness.py [--mutate]`, cwd = папка навыка. Только stdlib Python.
- Субпроцессы: `sys.executable`, list-args, `capture_output=True`, **`stdin=subprocess.DEVNULL`**.
  Наследование stdin-пайпа MCP-сервера вешает subprocess.run на Windows (проверено
  2026-12-13, Python 3.14); сервер уже передаёт DEVNULL, но харнесс обязан делать так же
  для своих дочерних процессов.
- Коды: 0 = все проверки прошли; 1 = провал; 2 = среда не готова (с причиной в stdout).
- `--mutate` ОБЯЗАН покраснить хотя бы одну проверку (exit 1). Паттерн: проверки гоняются
  на фикстурах (tests/fixtures/... или временные файлы через tempfile); мутация применяет
  точечную порчу к КОПИИ фикстуры и требует, чтобы проверка её поймала. Свои файлы навыка
  не мутировать и не портить. Каждая проверка печатает строку `ok <имя>` / `FAIL <имя>`.
- Классы:
  - **static** (8 навыков): харнесс обязан проходить на этой машине (Windows, Python 3.14,
    без JDK/Minecraft). Проверяет детерминированные утверждения навыка: скрипты на фикстурах,
    структура/ссылки прозы, правила. Минимум 3 содержательные проверки.
  - **windows** (windows-shell): гоняет cmd-регрессии через `subprocess.run(["cmd.exe","/c",...])`
    или существующие tests/test_*.py; на этой машине обязан проходить.
  - **dev-run** (6 навыков): статическая часть (фикстуры, lint) гоняется ВСЕГДА и мутируется;
    провал статической проверки → exit 1 даже без среды. Если статика прошла, но среды нет
    (java/gradle/папка Minecraft — по навыку) → exit 2 с причиной. `--mutate` краснит
    статическую часть → exit 1 и без JDK. Полные dev-прогоны только при готовой среде.
  - **external** (browse-like-user): статические проверки тела/ссылок всегда; живая часть
    требует браузерный MCP → без него exit 2 (признак готовности: env MAMORU_BROWSER_MCP=1).
- Шаблон:

```python
import subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
MUTATE = "--mutate" in sys.argv
fails = []
def check(name, ok):
    print(("ok " if ok else "FAIL ") + name)
    if not ok: fails.append(name)
# ... проверки на фикстурах; для --mutate: испортить копию фикстуры,
#     проверить, что проверка ловит порчу (иначе FAIL mutation-not-red)
sys.exit(1 if fails else 0)
```

## Доменные скрипты (новые, если нет)
CLI: `python scripts/<tool>.py <dir|path> [--key K]`. Печатают JSON в stdout.
- `kubejs_lint.py`, `port_check.py`, `quest_lint.py`: `{"violations":[{"file","line","rule","message"}]}`;
  exit 0 = чисто, 1 = есть нарушения, 2 = ошибка использования/среды.
- `config_probe.py <game_dir> <mod> [--key K]`: `{"winner","reason","candidates"}`; exit 0/2.
Правила брать из прозы соответствующего навыка; харнесс навыка гоняет скрипт на фикстурах
(чистая фикстура → exit 0; грязная → exit 1; мутация чистой фикстуры → краснеет).

## CHANGELOG
Каждый изменённый навык: новая запись в CHANGELOG.md — что/когда/почему, дата 2026-12-13,
пометка «порт DSH → Qwen MCP». Решение с записанной причиной не отменяется без нового довода.

## Особые действия по ТЗ §3
- project-journal: сжать прозу втрое; journal_lint/journal_compact уже обёрнуты сервером
  над scripts/journal_compact.py (check/compact).
- agent-delegation: оставить как дельту (приёмка/границы/экономика); механику брифинга
  отдать встроенному agent-delegation, в description явно «дополняет встроенный».
- skill-forge: СОХРАНИТЬ как гейт качества (красная мутация + CHANGELOG); scaffolding
  отдать extension-creator. /learn и auto-skill черновики обязаны пройти гейт до pin/promote.
- test-mutations: сжать; основа соглашения о харнессах.
- windows-shell: главный shell-навык под cmd.exe; слить scripts windows-shell-dsh
  (env_probe/eol/classpath_jar уже слиты) и знания references/dsh-shell.md (python.exe,
  JDK, кодировки, коды выхода); references/pitfalls.md сохранить.
- modpack-port-neoforge: references/port-from-1182.md уже добавлен миграцией.
- tps-optimization-neoforge: каталог модов вынести в references/mods.md.
- readable-docs: почти как есть (check_text/check_layout уже обёрнуты).

## Проверка исполнителем (обязательно перед сдачей)
Для каждого своего навыка из папки навыка:
1. `python scripts/harness.py` → ожидаемый код (static/windows: 0; dev-run: 0 или 2; external: 0 или 2).
2. `python scripts/harness.py --mutate` → static/windows: 1 (красная мутация); dev-run: 1
   (мутация статической части); external: 1 (мутация статической части) или 2 по среде.
3. Ссылки scripts/.../references/... в SKILL.md существуют; следов DSH/Claude не осталось.
