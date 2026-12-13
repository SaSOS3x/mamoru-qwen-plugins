// Грязный пример: ловушки Rhino и переименованные/скрытые члены 2101.
const dcBad = 1

StartupEvents.registry('item', event => {
    let e = event
    console.info(String.valueOf(5))
    let srv = Utils.server
    let id = e.getStringUUID()
    let lvl = e.level()
    e.hurt(e.damageSources().generic(), 4)
    let ent = e.getEntity()
    let pd = e.getPersistentData()
    let yaw = e.getYRot()
    e.teleportTo(0, 64, 0)
    let t = e.getGameTime()
    let d = String(e.dimension())
    e.enchant('minecraft:sharpness', 1)
    let c = e.getClass()
    let sys = Java.loadClass('java.lang.System')
    let f = FileConfig.of('config/x.toml')
    let v = cfg.get('a.b')
})
