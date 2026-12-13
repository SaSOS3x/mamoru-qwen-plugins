# Подключение mamoru к workspace Qwen Code

Два способа: плагин из Git (после публикации репозитория) или локальное подключение
(сразу, без публикации). Требования уже выполнены на этой машине: Python 3.14,
`mcp[cli]>=1,<2` установлен (`python -m pip install -r requirements.txt`).

## Способ A: плагин из Git
```
qwen extensions install <owner>/mamoru-qwen-plugins
```
Плагин сам ставит MCP-сервер (`mcp.json`, `${PLUGIN_ROOT}`) и навык-проводник
`mamoru-guide`. Reminder-хук добавить отдельно (ниже).

## Способ B: локально в workspace (например F:\Qwen\QwenWorkspace)

1. MCP-сервер — в `.qwen/settings.json` проекта (или `%USERPROFILE%\.qwen\settings.json`):
```json
{
  "mcpServers": {
    "mamoru": {
      "command": "python",
      "args": ["F:\\Qwen\\QwenWorkspace\\mamoru-qwen-plugins\\server\\main.py"],
      "env": {
        "MAMORU_SKILLS": "F:\\Qwen\\QwenWorkspace\\mamoru-qwen-plugins\\server\\skills",
        "MAMORU_LAB": "F:\\Qwen\\QwenWorkspace\\mamoru-qwen-plugins\\skills-lab"
      },
      "timeout": 30000,
      "trust": false
    }
  }
}
```
(если в settings.json уже есть другие ключи — добавить `mcpServers` к ним, не затирать).

2. Проводник — скопировать `skills/mamoru-guide/` в `.qwen/skills/mamoru-guide/` проекта.

3. Reminder-хук — скопировать `hooks/skill_reminder.json` в `.qwen/skill_reminder.json`
проекта и добавить в `.qwen/settings.json`:
```json
{
  "hooks": {
    "UserPromptSubmit": [
      { "hooks": [ { "type": "command", "command": "type .qwen\\skill_reminder.json" } ] }
    ]
  }
}
```
Хук печатает JSON с `hookSpecificOutput.additionalContext` — таблицей триггеров;
без него Qwen слабо сам вызывает навыки.

4. Таблицу триггеров из `QWEN.md` этого репо можно добавить в `QWEN.md` проекта.

## Проверка в действии
1. `/mcp` — сервер mamoru подключён, видны tools/prompts/resources.
2. Попросить: «покажи каталог навыков mamoru» → `catalog` (16 навыков).
3. «загрузи навык project-journal» → `get_skill` → тело с секцией ## Harness.
4. `/mamoru_project_journal` (prompt) и `@mamoru:skill/project-journal` (resource).
5. «прогони харнесс project-journal с мутацией» → `run_harness(skill, mutate=true)`
   → exit 0 + mutation_red: true.
6. Заглушки: `get_skill(name, agent="deepseek")` → status: stub (честно, без тела).
7. Журналы разработки: `lab_index` → `get_lab_journal("skill-forge")` (что привело к
   ошибкам, что помогло); resource `@mamoru:lab/project-journal`.
8. Smoke из терминала: `python tests/smoke_mcp.py --with-harness --with-domain --with-lab`,
   приёмка всех харнессов: `python tests/run_all_harnesses.py`.

Конфиг выше проверен вживую 2026-12-13 (Windows, Python 3.14): settings.json валиден,
hook-команда `type .qwen\skill_reminder.json` выдаёт корректный JSON, smoke 25/25.
После правки `.qwen/settings.json` нужна перезагрузка сессии Qwen — MCP-серверы
подхватываются при старте сессии.
