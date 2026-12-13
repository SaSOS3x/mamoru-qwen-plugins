---
paths:
  - 'config/**'
  - 'defaultconfigs/**'
name: neoforge-mod-configs
description: "Конфиги модов NeoForge 1.21.1: COMMON/CLIENT/SERVER/STARTUP *.toml, когда и где читаются, сидинг defaultconfigs, типы ModConfigSpec, значения из KubeJS, file watcher; проверенные факты Lost Cities, Lost Souls, The Hordes, BOP, TerraBlender, Distant Horizons. Триггеры: «конфиги не встали», «профиль не применился», «настройка не работает», «конфиг сбрасывается», «изменил toml, ничего не поменялось», «defaultconfigs не работает», config did not apply."
---

# Конфиги модов NeoForge 1.21.1

Правка конфига молча не применяется в четырёх точках: читается не тот файл, файл читается в другой момент,
значение не того Java-типа, или другой источник перекрывает. Сначала найди, какая именно: **читай реальные файлы
и `logs/debug.log`**, потом меняй. Факты сверены с FancyModLoader 4.0.44 / NeoForge 21.1 (ветка `1.21.1`) и
исходниками модов 1.21.1 (октябрь 2026); при смене версии перепроверяй исходник.

## Дерево файлов и победитель (скрипт)
Какой файл выиграет и почему — считает `scripts/config_probe.py` (файловая часть, без запуска игры):
```
python scripts/config_probe.py <game_dir> <mod> [--key K]
```
JSON `{"winner","reason","candidates"}`; exit 0 = успех (в т.ч. «мод не найден»), exit 2 = ошибка использования.
Порядок для одного файла: `saves/<world>/serverconfig/<f>` (перекрывает, только SERVER) > `config/<f>` >
`defaultconfigs/<f>` (только сеет отсутствующий `config/<f>`) > значения по умолчанию из ModConfigSpec (код jar).
`--key K` трассирует ключ: он приходит из файла-победителя, если тот его содержит; иначе из кода — **defaultconfigs
НЕ дополняет отсутствующие ключи уже существующего `config/`**. jar ищется по имени/modId (`META-INF/neoforge.mods.toml`,
zipfile + tomllib). Сервер отдаёт это как доменный tool `config_probe`.

## Где живут конфиги и когда читаются (NeoForge 21.1, FML 4.0.x)
| Тип | Файл | Когда грузится | Примечание |
|---|---|---|---|
| STARTUP | `config/<file>` | при регистрации мода (конструктор) | до startup-скриптов KubeJS |
| CLIENT | `config/<file>` | фаза Config loading, после конструктора + RegisterEvent | только клиент |
| COMMON | `config/<file>` | та же фаза, что CLIENT | глобально |
| SERVER | `config/<file>` — **глобально для всех миров** | `ServerLifecycleHooks.handleServerAboutToStart`, перед `loadLevel()` | перекрытие мира: `saves/<world>/serverconfig/<тот же путь>`; выгружается при остановке сервера |

- SERVER-конфиги переехали из per-world `serverconfig/` в `config/` в NeoForge 20.4 (PR #376). В `serverconfig/` мира
  теперь `readme.txt`, необязательные перекрытия и файлы, которые моды пишут туда сами (напр. `taczarmor-balancing.json`);
  отсутствие там `*-server.toml` — норма, не баг. Javadoc `ModConfig.Type.SERVER` всё ещё описывает старое поведение.
- Имя файла: `<modid>-<type>.toml`, если мод не задал своё (`lostcities/common.toml`). Тип ищи в исходнике:
  `container.registerConfig(ModConfig.Type.X, SPEC[, "name"])`.
- Часть модов ведёт свои системы конфигов (Framework, SpectreLib, Zeta/Quark грузятся рано, FTB — `.snbt`): проверяй по моду.

## defaultconfigs/ (что реально делает)
`fml.toml` `defaultConfigPath = "defaultconfigs"`. FML `ConfigTracker.setupConfigFile` копирует `defaultconfigs/<file>`
в целевой путь, **только когда целевого файла нет** (или он не разобрался и был удалён). Для всех четырёх типов.
Это **никогда не перекрытие**: раз `config/<file>` существует, правка `defaultconfigs/<file>` ничего не меняет.
Строка лога: `Loading default config file from path ...` (ConfigTracker, маркер CONFIG). «defaultconfigs не работает»
почти всегда значит: `config/<file>` создан раньше, чем появился файл defaultconfigs.

### Сделать defaultconfigs/ единственным местом правки (повторяемый приём)
Пусть парсит NeoForge; KubeJS-скрипт лишь удаляет устаревшую копию `config/<file>`, чтобы NeoForge снова засеял её из
`defaultconfigs/<file>`. Два скрипта одного пака (с навыком не поставляются — напиши заново по описанию):
- startup (старт игры, до COMMON): для каждого управляемого файла разобрать `defaultconfigs/<file>` NightConfig'ом и
  отказаться (WARN, оставить `config/`), если файл отсутствует, невалиден, пуст или содержит ключ, которого нет в текущем
  `config/<file>` (= старый формат); иначе `JsonIO.write('config/<file>', null)` (= удалить). NeoForge скопирует defaultconfigs
  и загрузит с верными типами и таймингом.
- server (когда сервер не запущен — скрипты грузятся до старта мира): заново удалить управляемые SERVER-файлы, чтобы правки
  дошли до следующего мира без рестарта; на `ServerEvents.loaded` сравнить каждый ключ файла с `ConfigValue.get()` и залогировать
  `defaultconfigs/<file>: N/M values live ...`. Держи три списка синхронно: управляемые при старте, только-SERVER, таблица проверки
  (файл → класс конфига + поле).
- Границы: правки управляемых файлов из внутриигровых экранов конфигов теряются при следующем старте; COMMON работает, только
  если мод грузит его в обычной фазе (сравни время `Loaded TOML config file` в debug.log с `[KubeJS Startup/] Loaded script`);
  STARTUP так управлять нельзя.
- В порте DeceasedCraft: `kubejs/startup_scripts/defaultconfigs_sync.js` и `kubejs/server_scripts/config/defaultconfigs_loader.js`;
  три списка — `DC_MANAGED_CONFIGS`, `DC_SERVER_MANAGED`, `DC_CHECK`.
- Никогда не копируй конфиг из другой версии Minecraft как есть (1.20.1 → 1.21.1): перенеси значения в файл, который сгенерировала
  новая версия мода, затем клади в `defaultconfigs/`. NeoForge молча дропает неизвестные ключи с общим WARN
  (`Configuration file ... is not correct. Correcting`) и `.bak`, без поключевой детализации. (В порте DeceasedCraft переносит
  `config_port.py` — см. навык `modpack-port-neoforge`.)

## Значения из скриптов (только когда файл не может)
- `ConfigValue.set(v)` **не пишет на диск** (зови `spec.save()`), не шлёт событие, не валидирует, обновляет кэш только для
  значений без `worldRestart()`/`gameRestart()`. До загрузки конфига бросает `Cannot set config value without assigned Config
  object present`. `get()` кэшируется; кэш сбрасывается при загрузке/перезагрузке.
- Типы: `IntValue`→`Integer`, `LongValue`→`Long`, `DoubleValue`→`Double`, `BooleanValue`→`Boolean`, `ConfigValue<String>`→`String`,
  списки→`java.util.List<String>`. `set()` на `IntValue` из JS получает **Double** для JS-числа (generic `T` не разрешён);
  кэшированный Double делает `getAsInt()` → `ClassCastException` (после `save()` + перезагрузки значение читается как int).
  Оборачивай `Integer.valueOf`.
- Доступ через публичную спеку: `Java.loadClass(cls)[field].getValues()`, обойти `valueMap()` до `section.key → ConfigValue`.

## File watcher и коррекция
- `fml.toml disableConfigWatcher = false` (по умолчанию): изменённый файл перезагружается на лету (`ModConfigEvent.Reloading`)
  для всех файловых типов; watched-путь — разрешённый (перекрытие, если есть). Моды с кэшем значений могут игнорировать.
- Файл не по спеке: бэкап `<name>-1.toml.bak` (до 5), коррекция (неизвестные ключи убраны, отсутствующие добавлены с дефолтами),
  перезапись. Много `.bak` = кто-то упорно пишет устаревший файл.

## Отладка «конфиг не применился»
1. `logs/debug.log`: `Config file <f> for <mod> tracking` (регистрация), `Loaded TOML config file <full path>` (какой файл, когда),
   `Found config file override in path`, `Loading default config file from path`. В `latest.log` DEBUG-строк нет.
2. Какой файл выиграл: `saves/<world>/serverconfig/<f>` > `config/<f>`; `defaultconfigs/<f>` лишь сеет отсутствующий (см. config_probe).
3. Тайминг: нужно ли значение до загрузки файла (напр. worldgen при первой загрузке датапаков требует COMMON, не SERVER)?
4. Перекрытия на лету: выбор в GUI (кнопка Lost Cities «Cities»), данные в мире, свой кэш мода.
5. Скрипты: своя сводка / check-строка в latest.log; ошибки `[KubeJS Server/]` вроде «ambiguous» перегрузок (см. `kubejs-neoforge-2101`).
6. Подтверди на диске: `config/`, `defaultconfigs/`, `saves/<world>/serverconfig/`, `.bak`.

## Особенности модов (1.21.1, сверено по исходникам/jar)
**Lost Cities 1.21-8.4.x** (`mcjty.lostcities.setup.Config`: `COMMON_CONFIG`, `SERVER_CONFIG`, `resetProfileCache()`)
- Профили: JSON в `config/lostcities/profiles/` (кастомные добавляются к `ProfileSetup.STANDARD_PROFILES`).
- `getProfileForDimension(level, dim)`: COMMON `profiles.dimensionsWithProfiles` (`"<dim>=<profile>"`, дефолт мода
  `lostcities:lostcity=biosphere`, `lostworlds:abyss=biosphere_caves`) заполняет кэш первым; для overworld запись кэша затем
  ПЕРЕКРЫВАЕТСЯ первым непустым из: профиль из экрана Create World «Cities» (`profileFromClient`, сохраняется в мир) >
  профиль в мире (`LostData`) > SERVER `profiles.selectedProfile` (+`selectedCustomJson`). Строка `minecraft:overworld=<profile>`
  в `dimensionsWithProfiles` — лишь запасной вариант, когда все три пусты; рабочий дефолт — `selectedProfile` в
  `config/lostcities-server.toml`. (Сверено 2026-10-12 декомпиляцией `Config` из lostcities-1.21-8.4.4.jar; это отменяет старую
  заметку, будто COMMON-список перекрывает выбор GUI — нет.) Сброс кэша на `ServerAboutToStartEvent`, `Config.reset()` при остановке.
- `lostcity.forceSpawnBuildings`: если за `spawnCheckAttempts` чанков ничего не найдено, создание мира **крашится**.
- `/lostcities map` (карта 41x41 в лог), `/lostcities locate <building>` (30 чанков).

**Lost Souls 1.21-5.0.1** (`mcjty.lostsouls.setup.Config.SERVER_CONFIG`, секция `general`)
- Здания орд: датапак-реестр `data/<ns>/lostsouls/buildings/*.json` (buildings, multibuildings, mobs, weapons/armour, effects,
  healthbonus, damagebonus, mobamounts{min,max}, hauntedchance). Глобальные списки — запасные; `getDefaultSettings()` кэширует.
- Глобальные запасные списки (mobs, randomWeapons..., randomEffects напр. `1.0=minecraft:glowing,0`) — **приватные** поля:
  доступ через публичную спеку `Config.SERVER_CONFIG`, путь `general.<key>`.
- Сообщения — ключи перевода (`Component.translatable`).
- **`useChunkCheck` одинаков в 1.20.1 (Lost Souls 4.1.6) и 1.21.1 (5.0.1)** (байткод обоих jar: тот же `spawnMob`, тот же
  комментарий jar; только комментарий старого конфига 4.1.6 читается иначе; сверено 2026-10-08). `true` = мобов Lost Souls в
  коробке здания (footprint, multibuildings + 1 чанк на +X/+Z) <= `totalMobs - killed` (+1, тест `<=`): орда перестаёт расти,
  пока не зачищена; `spawnMaxNearby`/радиус игнорируются. `false` = только `spawnMaxNearby` (+1) на коробку (2r+1)^3 вокруг
  каждой точки спавна, БЕЗ лимита здания — незачищенная орда растёт. (Бета DeceasedCraft 5.10.17 на 1.20.1 использует `true`.)
- Int: serverTickTimeout, spawnMaxNearby, spawnMaxNearbyRadius, minMobs, maxMobs, sphereMinMobs, sphereMaxMobs; Long: messageInterval.

**The Hordes 1.21.1-1.6.3f** (COMMON, `net.smileycorp.hordes.config.CommonConfigHandler.config`)
- Ключи 1.20.1 исчезли: `Infection.infectVillagers`, `villagerInfectChance`, `playerInfectChance`; `Misc."Zombie Players"` →
  верхний уровень `"Zombie Players"`. Заражение теперь данные: на удар `chance = infectivity × (1 − infection_resistance)`;
  база infectivity = `chance` на сущность в `config/hordes/data/hordes/infection/infection_entities.json` (заражают только
  перечисленные мобы), база сопротивления игрока = `Infection.playerInfectionResistance` (+ `wearables_protection.json`),
  конверсии в `infection_conversions.json`. Пак 1.20.1 использовал ТЕГ сущностей (`tags/entity_types/infection_entities.json`) +
  один глобальный `playerInfectChance` — при переносе перемести оба в новые файлы; дефолты мода сильно иные
  (zombie 0.75 × 0.75 = 56%/удар). (Тот сетап 1.20.1 — бета DeceasedCraft 5.10.17.)
- Данные волн: датапак в `config/hordes/` (`data/hordes/horde_data/tables|scripts`); ставь `config/hordes/hordes-info.json`
  `"data_version": -1`, иначе мод регенерирует. `hordes:player_day` = `day > value`; день 0 → таблица по умолчанию.
- `hordeEventByPlayerTime = true` считает время игрока (`/time` его не двигает). `/hordes start <player> <ticks>`.

**Distant Horizons 3.3.2** (`config/DistantHorizons.toml`, клиент; сверено в Space Journey 2026-10-14..23 по jar и логам игры;
на других версиях перепроверяй)
- DH не следит за файлом (нет file watcher в коде конфига): правь при закрытой игре. Внутриигровые тумблеры доходят до файла
  неполно ('rendering off' записался как `rendererMode = "DISABLED"` в `[client.advanced.debugging]`, 'distant generation off'
  вовсе нет): копируй файл перед опытом и восстанавливай после.
- LOD строятся во всех измерениях. В плоском/пустом кастомном измерении грубый генератор поверхности DH заполняет каждый пустой
  столбец водой от `min_y` до уровня моря плоского генератора (-63): тёмно-синие плиты в пустом небе (Space Journey: измерение
  с `min_y` -2032). Перечисли такие измерения в `[client.advanced.graphics.experimental] ignoredDimensionCsv` (id через запятую):
  это отключает рендер и приём чанков там, но НЕ генерацию LOD (~10 МБ LOD всё равно записалось в одном тестовом полёте), и
  форсит ванильный туман. Проверка: строка лога `DH set to ignore dimensions: [...]`.
- С Chunks Fade In 3.0.26 держи `[client.advanced.graphics] enableSsao = false`: CFI внедряет `TexCoord` в SSAO-шейдер DH,
  DH 3.3.2 именует его `texCoord` (лог: `error C1503: undefined variable TexCoord`; DH отключает рендер и печатает шейдер в чат).
  С выключенной настройкой: C1503 нет в 6 последующих запусках с загруженными шейдерами DH.

**Biomes O' Plenty / TerraBlender**: `config/biomesoplenty/biome_toggles.json` (`<biome>_enabled`) — только новые миры.
TerraBlender внедряет регионы BOP в любой overworld-источник `multi_noise`, в т.ч. заданный датапаком.

## Паспорт
Создан: 2026-10 из порта DeceasedCraft 1.21.1 (конфиги ~40 модов, сидинг defaultconfigs, настройка Lost Cities / Lost Souls / Hordes).
Сверено: октябрь 2026 по FancyModLoader 4.0.44, NeoForge 21.1 и исходникам/байткоду названных версий модов; порядок профилей
Lost Cities перепроверен 2026-10-12 на lostcities-1.21-8.4.4; блок Distant Horizons — 2026-10-23 (jar DH 3.3.2 и логи тестовой
игры Space Journey). Текст навыка тестировался в Claude Code (прежний харнесс, шаг 5 skill-forge, исполнители Opus, судьи Sonnet,
2026-10-25): блок DH, одна задача, прежний : новый 6:9 и 7:10 у двух слепых судей — новый лучше; остальные блоки исполнителем
не прогонялись. **В Qwen эти замеры не перемерялись.** Новая статическая проверка — `scripts/config_probe.py` + харнесс ниже
(доказывает файловую логику победителя на фикстурах, без игры).
Границы: только NeoForge 21.1 / Minecraft 1.21.1 (старый Forge держит SERVER per-world; правила Forge-era `serverconfig` иные).
Блоки по модам верны только для названных версий. config_probe покрывает файловую часть (config/, defaultconfigs/, serverconfig/,
jar по имени); он не читает код мода и не знает кастомные имена конфигов, не выводимые из имени мода, — тип и имя сверяй в исходнике.
История: CHANGELOG.md рядом (что, когда, почему).

## Harness
Доказывает: config_probe верно разрешает победителя конфига (config/ vs defaultconfigs/ vs jar), сидинг, --key и exit 2 на фикстурах game_dir.
Запуск: python scripts/harness.py [--mutate]   (из папки навыка)
Ожидание: exit 0 = проверено; exit 1 = провал; exit 2 = среда не готова
Класс: static
Мутация: --mutate обязан покраснить хотя бы одну проверку
Не покрывает: запуск игры/NeoForge, чтение кода мода, кастомные имена конфигов, внутриигровые GUI-перекрытия и кэши модов.