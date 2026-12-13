# Draft: new section 10 for `minecraft/neoforge-dev-experiments`

Proposed file: `skills/minecraft/neoforge-dev-experiments/SKILL.md`
Insert after section 9 ("An autotest in the player's game folder"), before `## Traps`.

---

## 10. One verification gate instead of a pile of green ticks

A mod usually ends up with `build selftest` plus several headless worlds (`runCheckWorld`,
`runCheckWorldBig`, `runCheckSengoku`, ...). Running "the check that seemed relevant" is how a
red check survives for weeks: in sengoku-expansion two worlds were failing for an unknown
time because the bathymetry check was added later and those two runs were never repeated
(2026-12-09). Wire every run into **one entry** and make the entry the definition of done:

```powershell
# tools/verify_all.ps1 - build, selftest, every headless world, then parse each summary
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\verify_all.ps1
# verify: 11 of 11 checks passed
```

The script does four things that a person forgets:

1. deletes each `summary.txt` before its run, so a stale summary cannot pass for a fresh one;
2. treats a missing summary as `NO-RESULT`, not as success - a run that never loaded is not green;
3. reads the `RESULT PASS` line from the summary and ignores Gradle's exit code, which can be 0
   while the check is red;
4. prints one table (check, state, detail, seconds) and exits non-zero if anything is not PASS.

Give it `-SkipBuild` for a fast world-only loop and `-Only world,big` for a subset. Because the
summary parse is the contract, checks may be added and removed without touching the script.

**Checks that may not apply must say so.** A png map without `depth.png` cannot have a deep
ocean, and a map without `water.png` cannot have rivers. Write an explicit line
(`map carries a depth layer (sampled 512 sea points, 0 with depth); ... skipped`) and skip the
follow-up comparisons; only a map that *has* the layer and fails its checks is red. Silent
green hides the absence, silent red blames the map for missing data.

**State the three claims separately in the report:** built (`BUILD SUCCESSFUL`), checks green
(fresh table), and installed (`jar` copied *and* client restarted). "Jar in the mods folder"
proves nothing while the old process still runs - the sengoku-expansion user was looking at an
older build twice for exactly this reason.

---

## CHANGELOG entry to add

```markdown
## 2026-12-09 | Раздел 10: одна цепочка проверок вместо набора галочек

Что: добавлен раздел 10 - один скрипт, который прогоняет сборку, офлайн-тесты и все
headless-миры, удаляет старые summary, считает отсутствие summary за NO-RESULT, читает
`RESULT PASS` вместо кода возврата Gradle, печатает таблицу; плюс правило «неприменимая
проверка говорит об этом вслух» и разделение трёх утверждений: собрано / проверено / установлено.

Почему: в sengoku-expansion два мира были красными неизвестно сколько - проверки батиметрии
и рек добавили позже, а эти два прогона больше не запускали. Цепочка нашла это первым же
полным прогоном (журнал навыка mod-verification-gate, запись 2026-12-09 «тест»).

Проверено: полный прогон 11 шагов на sengoku-expansion, 16 минут; после правки неприменимых
проверок - 11/11 PASS (журнал проекта sengoku-expansion, notes/JOURNAL.md).
```
