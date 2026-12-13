// requires: client
ItemEvents.modifyTooltips(event => {
    event.modify('dc:part', item => {
        item.add(Text.gray('DC part'))
    })
})
