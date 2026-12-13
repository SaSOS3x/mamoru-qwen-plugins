# История изменений: modpack-port-neoforge

Что менялось в навыке, когда и почему. Новые записи добавляются в конец. Навык вырос из порта DeceasedCraft на 1.21.1. История
той работы лежит в `_port/HANDOFF.md` порта, в плагин она не входит.

## 2026-10 | Создан в порте DeceasedCraft 1.21.1
Что: метод и инструменты переноса сборки с Forge 1.20.1 на NeoForge 1.21.1: дата-мод из данных старой сборки, здания и палитры
Lost Cities, лут, теги, главы FTB Quests, замена мода, у которого нет версии под 1.21.1.
Почему: порт повторял одни и те же шаги конвертации глава за главой.

## 2026-10-12 | v33 и v34: только метод
Что: v33 перенесла датированное состояние порта в `_port/reports/skills_moved_state_v33.md`. Второй проход v34 переписал текст
как метод: раздел про Cowork и состояние проекта убраны, добавлен блок ролей, примеры подписаны. Вынесенный текст лежит в
`_port/reports/skills_removed_text_v34.md`.
Почему: отдельная проверка (Fable) нашла смешение метода и состояния проекта, а навык уходил в плагин для всех проектов.
Проверено: переписанный текст исполнитель с чистым контекстом не проходил.

## 2026-10-12 | В маркетплейсе mamoru-plugins
Что: навык лежит в плагине minecraft-modding.
Почему: решение пользователя держать все навыки и инструменты в одном маркетплейсе, общем для проектов.

## 2026-10-12 | Папка an_world.py
Что: у `an_world.py` указана папка `_port/tools/an_blocks/`.
Почему: повторная проверка плагинов нашла скрипт без пути, и читатель не мог его найти.

## 2026-10-12 | Журнал изменений на русском
Что: записи этого файла переведены на русский.
Почему: решение пользователя вести журналы изменений всех навыков по-русски, ведь записи «почему» прежде всего для него.

## 2026-10-25 | Консоль лаунчера, дубли modId, проверка патчей при обновлении цели
Что: шаг 4 «Working loop»: исключения потоков модов читать в консоли лаунчера (TLauncher `tl-logger*.txt`, вывод задачи
Gradle). «Safe replacement of files»: до установки jar искать одинаковые `modId` во всех `[[mods]]` всех jar. «Lessons that cost
hours»: проверка целей миксинов не только для модов генерации, а для любого мода, который патчит другой, и при обновлении цели;
строка `Critical injection failure` и пример Chunks Fade In с DH. Паспорт называет факты из Space Journey.
Почему: в Space Journey 2026-10-14 причина неработающего DH была только в консоли TLauncher (6 запросов ушло на разбор кода),
Chunks Fade In 3.0.26 сломал DH 3.3.3 и SSAO DH 3.3.2 (два запуска у пользователя), а Cosmonautics 26.08.307 несёт второй мод
`dimensional_sable` в своём mods.toml, и отдельный jar рядом остановил бы FML (поймал dev-сервер). Опора: дневник Space Journey
(`_project/JOURNAL-архив.md`), разбор журналов 2026-10-23 и проверка скептиков workflow wf_6513e25f-1ba. Журнал:
`skills-lab/modpack-port-neoforge/JOURNAL.md`.
Проверено: скептиком по логам игры (в 16 latest/debug-логах нет ни одной строки STDERR, в latest.log запуска 2026-10-14 13:56 нет
строки injection), по mods.toml jar Cosmonautics и latest.log 2026-10-19. Сам tl-logger за 2026-10-14 уже удалён, текст
исключения взят из дневника. Тест с навыком и без пока не прогонялся.
Тест 2026-10-25: только S-13, одна задача (обновить JEI 19.44 -> 19.64 при патчерах Swift Copy и Polymorph), прежний текст : новый 6:8 и 6:8 у двух слепых судей, новый лучше (прежний объявил Polymorph совместимым), принят; S-15 и S-38 не тестировались; фраза выше «тест пока не прогонялся» устарела; запись журнала навыка от 2026-10-25 (тест).

## 2026-11-02 | Порт в DeepSeek Harness
Что: навык перенесён в mamoru-dsh-plugins, фронтматтер под DSH (name + description до 500 знаков), пути скриптов относительные, команды оболочки под Windows PowerShell 5.1. Блок сборки переведён на `powershell` (продолжение строки обратной кавычкой вместо `\`), шаг 6 «Working loop» переписан под 5.1 (`&&`, `||` и тернарник `? :` - ошибка разбора, `2>&1` - NativeCommandError, `python -X utf8` или `$env:PYTHONIOENCODING='utf-8'` вместо bash-присваивания), «same plugin» и «Cowork cloud» заменены на репозиторий и облачную песочницу.
Почему: DSH не понимает .claude-plugin и CLAUDE_SKILL_DIR, дерево навыков плоское.
Проверено: python check_skills.py (после порта всех навыков).

## 2026-12-13 | Порт DSH → Qwen MCP: правила → port_check/quest_lint, харнесс, cmd.exe
Что: проза порта 1.20.1 Forge → 1.21.1 NeoForge сохранена (проверенные знания и границы не убраны). Добавлены `scripts/port_check.py` (8 правил: forge-import, forge-onevent, forge-tag-ns, plural-data-folder, set-nbt, looting-enchant, stored-enchantments, zombie-extreme-old) и `scripts/quest_lint.py` (5 правил: quest-id-top-bit, quest-text-format, quest-legacy-tag, quest-kubejs-ns, quest-itemfilters) — JSON `{violations:[{file,line,rule,message}]}`, exit 0/1/2, только stdlib, по .json/.snbt/.js/.toml/.cfg и путям датапаков. Добавлен `scripts/harness.py` (класс static, 7 проверок + 2 мутации чистых фикстур). Секция `## Harness` приведена к формату контракта. Замены DSH→Qwen: блок сборки переведён с PowerShell на cmd.exe (`^` вместо обратной кавычки), шаг 6 «Working loop» переписан под cmd.exe/run_shell_command (PowerShell только как вызываемая программа), `write`→`write_file`, `CLAUDE.md`/`AGENTS.md`→`QWEN.md` (в теле и в references/port-from-1182.md). Добавлена ссылка на references/port-from-1182.md и раздел «Static checks (scripts)». Скрипты форсят UTF-8 stdout/stderr.
Почему: порт Mamoru из DSH в Qwen Code (MCP-сервер + тонкий плагин); сервер объявил port_check/quest_lint как доменные tools-обёртки, детерминированные правила уходят из прозы в скрипты, навык доказывается харнессом с красной мутацией.
Проверено: `python scripts/harness.py` → exit 0; `--mutate` → exit 1 (FAIL port-clean-exit0 (mutated), FAIL quest-clean-exit0 (mutated)). port_check/quest_lint прогнаны вручную: чистая фикстура → 0, грязная → 1 со всеми правилами, несуществующая папка → 2. Замеры текста в DSH/Claude Code в Qwen не перемерялись (отмечено в паспорте).
