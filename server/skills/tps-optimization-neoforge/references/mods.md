# Performance mods for NeoForge 1.21.1

Каталог модов производительности, вынесенный из тела навыка `tps-optimization-neoforge` (раздел 6) по ТЗ порта
DSH → Qwen MCP. Проверенные знания сохранены без изменений. Checked 2026-10-08; re-check versions.
Правило навыка: ставь по одному и меряй профилем (spark); доля в профиле — потолок прибавки, а не обещание.
Совместимость ниже сверена по mods.toml / байткоду в порте DeceasedCraft и Space Journey (октябрь 2026);
в Qwen не перемерялось — перепроверяй на своих версиях.

## Try one at a time with a profile
- **Lithium** (official NeoForge build; test Create Aeronautics / Sable ships, fallback `mixin.entity.collisions=false`).
- **Immersive Optimization** (entity / block entity tick rate by distance and visibility; blacklist mobs that must keep full AI).
- **Let Me Despawn** (+ Almanac; mobs with picked-up items despawn).
- **Entity Culling** (client).
- **ModernFix** (keep `dynamic_resources` / `dynamic_entity_renderers` off with KubeJS / Connector / GeckoLib).
- **FerriteCore**.
- **ImmediatelyFast** (client; test with Sodium 0.8).
- **AllTheLeaks**.

## Alternatives / low
- **ServerCore** (activation range - not together with Immersive Optimization).
- **ScalableLux** (not with Sable / Create Aeronautics: Sable 2.0.6 declares it incompatible in its mods.toml, checked
  2026-10-23; Sable also refuses Sodium older than 0.8.12-alpha.2).
- **Clumps**, **BadOptimizations**, **Noisium**.

## Do not add
- **Async**, **Moonrise** (crashes Sable), **Radium / Canary / Starlight** (replaced), **Embeddium** next to Sodium,
  Fabric copies through Connector, **Universal Optimization** (switches collisions off, global spawn caps).
- **MCreatorMemFix** has no 1.21.1 build and the 1.21.1 MCreator mods do not need it.