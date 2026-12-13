package example.terrain.mixin;

// Грязная фикстура: нет @Pseudo, нет 0.0F (город не обнуляется в полосе).
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(targets = "mcjty.lostcities.worldgen.lost.cityassets.WorldStyle", remap = false)
public abstract class MixinWorldStyle {
    @Inject(method = "getCityChanceMultiplier(Lmcjty/lostcities/worldgen/IDimensionInfo;Lmcjty/lostcities/varia/ChunkCoord;)F",
            at = @At("RETURN"), cancellable = true, remap = false)
    private static void zones$strip(Object provider, Object chunk, CallbackInfoReturnable<Float> cir) {
        int chunkX = 0;
        int centreX = (chunkX << 4) + 8;
        if (true /* Level.OVERWORLD */) {
            cir.setReturnValue(cir.getReturnValue());
        }
    }
}
