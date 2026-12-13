# Mamoru в этом проекте

Навыки живут в MCP-сервере `mamoru` (плагин mamoru-qwen-plugins). Проводник — навык
`mamoru-guide`. Порядок: `catalog` → `get_skill(name)` → доменные tools → `run_harness`.

## Триггер → навык
| Триггер | Навык |
|---|---|
| многошаговый проект, план, дневник | project-journal |
| приёмка отчёта субагента, границы/экономика делегирования | agent-delegation (дополняет встроенный) |
| новый навык из опыта, гейт качества | skill-forge |
| проверка ловит обещанное, красная мутация | test-mutations |
| cmd.exe, .bat/.cmd, кодировки, коды выхода, python.exe, JDK | windows-shell |
| живые цены, доставка, маркетплейс (браузерный MCP) | browse-like-user |
| текст для людей, отчёт docx, вычитка | readable-docs |
| KubeJS 2101, ошибки Rhino | kubejs-neoforge-2101 |
| конфиги модов 1.21.1, config/ не применился | neoforge-mod-configs |
| порт сборки 1.20.1→1.21.1, перенос с 1.18.2, квесты | modpack-port-neoforge |
| Lost Cities, зоны биомов, миксин | lostcities-biome-zones-mixin |
| density-функции, TerraBlender, рельеф 1.21 | minecraft-worldgen-density-1-21 |
| лаги сервера, spark, TPS | tps-optimization-neoforge |
| автотесты мода в Gradle dev-прогонах | neoforge-dev-experiments |
| клиентский HUD, оверлей | neoforge-client-hud |
| Fabric-мод на NeoForge через Connector | sinytra-connector-server-patch |

## Правило харнесса
Перед «готово» по навыку: `run_harness(skill)` → exit 0; static-навыки дополнительно
`run_harness(skill, mutate=True)` → `mutation_red: true`. Без красной мутации харнесс
не считается харнессом. exit 2 = среда не готова — скажи честно, не имитируй проверку.

## Разделение со встроенными
Механика брифинга → встроенный `agent-delegation`; приёмка → mamoru.
Упаковка → `extension-creator`; гейт качества → mamoru `skill-forge` (не удалять).
Ревью/оркестрация → встроенные; доменные проверки → mamoru tools.
