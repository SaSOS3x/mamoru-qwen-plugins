// priority: 5
const dcIng = s => s.startsWith('#') ? { tag: s.substring(1) } : { item: s }

ServerEvents.recipes(event => {
    event.custom({
        type: 'create:crushing',
        ingredients: [dcIng('minecraft:iron_helmet')],
        processing_time: 150,
        results: [{ id: 'minecraft:iron_nugget', count: 4, chance: 0.5 }]
    }).id('dc:scrap/iron_helmet')

    event.remove({ output: 'minecraft:iron_helmet' })

    let n = 0
    event.findRecipes({ input: '#c:ingots/iron' }).forEach(r => {
        let type = r.json && r.json.has('type') ? String(r.json.get('type').getAsString()) : ''
        r.getOriginalRecipeIngredients().forEach(ing => {
            let stacks = ing.getStackArray()
            if (stacks.length > 0) { console.info(`[DC] ${type} -> ${String(stacks[0].id)}`) }
        })
        n++
    })
    console.info(`[DC] recipes: ${n} done, 0 skipped, 0 errors`)
})

ServerEvents.commandRegistry(event => {
    event.register(event.commands.literal('dczones').requires(src => src.hasPermission(2))
        .executes(ctx => {
            let src = ctx.getSource()
            try {
                src.sendSystemMessage(Text.gold('ok'))
            } catch (e) {
                src.sendSystemMessage(Text.red('/dczones failed: ' + e))
            }
            return 1
        }))
})
