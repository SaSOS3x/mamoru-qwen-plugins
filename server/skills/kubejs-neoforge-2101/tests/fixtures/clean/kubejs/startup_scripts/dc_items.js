// priority: 10
// requires: neoforge
// Чистый пример: KubeJS 2101 поддерживает let/const/стрелки/шаблонные строки.
const $DCShield = Java.loadClass('net.minecraft.world.item.ShieldItem')
const $DCProps = Java.loadClass('net.minecraft.world.item.Item$Properties')

StartupEvents.registry('item', event => {
    event.create('dc:part', 'pickaxe')
        .tier('dc:t2')
        .attackDamageBaseline(2)
        .speedBaseline(-2.4)
        .maxDamage(500)
    event.createCustom('dc:shield', () => new $DCShield(new $DCProps().durability(400)))
})

ItemEvents.toolTierRegistry(event => {
    event.addBasedOnExisting('dc:t2', 'iron', tier => {
        tier.repairIngredient = 'minecraft:iron_ingot'
    })
})
