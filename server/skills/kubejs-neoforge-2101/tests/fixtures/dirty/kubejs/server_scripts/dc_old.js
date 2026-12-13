// Устаревшие API 1.20.1 -> 2101.
ServerEvents.recipes(event => {
    event.recipes.create.crushing('minecraft:iron_nugget', '#forge:ingots/iron')
    let playtime = player.nbt.playtime
    event.findRecipes({ input: '#forge:ingots/iron' }).forEach(r => {
        r.getOriginalRecipeIngredients().forEach(ing => {
            let items = ing.getItems()
            console.info(items)
        })
    })
})
