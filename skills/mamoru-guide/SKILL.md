---
name: mamoru-guide
description: Entry point to the Mamoru MCP skill library. Use BEFORE writing code for
  NeoForge/KubeJS/modpack ports/worldgen/TPS, Windows cmd/bat, project journal,
  delegation acceptance, skill forging, docx reports, marketplace browsing.
  Skills live in the mamoru MCP server, not locally.
---
# Mamoru guide

Навыки Mamoru живут в MCP-сервере `mamoru`, не локально. Этот проводник — единственный
локальный навык; он учит пользоваться сервером.

## Порядок работы
1. `catalog` → сопоставь задачу с `triggers`/`description`/`paths`.
2. `get_skill(name)` → следуй телу навыка ТОЧНО; не выдумывай содержимое.
3. Предпочитай доменные tools пересказу прозы: `config_probe`, `kubejs_lint`,
   `port_check`, `quest_lint`, `journal_lint`, `journal_compact`, `spark_summary`,
   `spark_chains`, `check_text`, `check_layout`, `env_probe`, `analyze_batch`.
4. Перед «готово»: `run_harness(skill)` → exit 0; для static-навыков также
   `run_harness(skill, mutate=True)` → `mutation_red: true`. exit 2 = среда не готова
   (JDK/Gradle/Minecraft/браузерный MCP) — честно скажи, что не проверено.
5. Явный вызов: `/mamoru_<name>` (дефисы → подчёркивания) или `@mamoru:skill/<name>`.
   Референсы: `get_reference(skill, file)`.
6. Перед правкой навыка и при разборе прошлых решений: `lab_index` → `get_lab_journal(name)`
   (журнал разработки skills-lab: что привело к ошибкам, что помогло; `archive=true` — архив).
   Журнал навыка ведётся по skill-forge (4 типа записей), дневник проекта — по project-journal.

## Разделение по агентам
`get_skill(name, agent=...)`: `qwen` — активный профиль; `deepseek` и `claude` — заглушки
(status=stub, тела нет). Не выдавай stub-профиль за проверенную адаптацию. Список: tool `agents`.

## Сосуществование со встроенными навыками Qwen
- Механика брифинга субагентов → встроенный `agent-delegation`; приёмка/границы/экономика → mamoru.
- Упаковка навыков/расширений → встроенный `extension-creator`; гейт качества (красная
  мутация + CHANGELOG «что/когда/почему») → mamoru `skill-forge`. НЕ удалять skill-forge.
- Ревью/оркестрация → встроенные `review`/`simplify`/`workflow-*`; доменные проверки → mamoru tools.

Если сервер недоступен — скажи об этом прямо и не подменяй навыки догадками.
