package example.terrain.mixin;

// Миксин на источник биомов. HEAD (не RETURN): Biolith (priority 900) и TerraBlender
// (1000) отменяют getNoiseBiome на HEAD, поэтому RETURN-инъектор был бы мёртв.
// priority 100 < 900 -> применяется раньше; guard повторного входа на поток/источник.
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = net.minecraft.world.level.biome.MultiNoiseBiomeSource.class, priority = 100)
public abstract class MixinMultiNoiseBiomeSource extends net.minecraft.world.level.biome.BiomeSource {

    // BiomeHook: per-thread, per-source re-entry guard
    private static final ThreadLocal<Object[]> REENTRY = new ThreadLocal<>();
    private static boolean inside(Object source) { return REENTRY.get() != null && REENTRY.get()[0] == source; }
    private static Object[] enter(Object source) { Object[] prev = REENTRY.get(); REENTRY.set(new Object[]{source}); return prev; }
    private static void leave(Object[] prev) { REENTRY.set(prev); }

    @Inject(method = "getNoiseBiome(IIILnet/minecraft/world/level/biome/Climate$Sampler;)Lnet/minecraft/core/Holder;",
            at = @At("HEAD"), cancellable = true)
    private void zones$getNoiseBiome(int q, int y, int z, Object sampler, CallbackInfoReturnable<Object> cir) {
        if (inside(this)) return;                 // повторный вход -> отдаём ответ других модов
        Object[] prev = enter(this);
        try {
            // координаты QUARTS: block = (q << 2) + 2
            int blockX = (q << 2) + 2;
            int blockZ = (z << 2) + 2;
            // ... получить ответ всех модов, трансформировать, отменить с этим значением
            cir.setReturnValue(cir.getReturnValue());
        } finally {
            leave(prev);
        }
    }
}
