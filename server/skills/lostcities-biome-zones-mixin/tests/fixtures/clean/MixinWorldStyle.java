package example.terrain.mixin;

// Полоса без городов на границе стилей Lost Cities. @Pseudo (класс мода), remap = false.
// getCityChanceMultiplier никто не отменяет на HEAD -> инъекция на RETURN, cancellable.
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Pseudo
@Mixin(targets = "mcjty.lostcities.worldgen.lost.cityassets.WorldStyle", remap = false)
public abstract class MixinWorldStyle {

    @Inject(method = "getCityChanceMultiplier(Lmcjty/lostcities/worldgen/IDimensionInfo;Lmcjty/lostcities/varia/ChunkCoord;)F",
            at = @At("RETURN"), cancellable = true, remap = false)
    private static void zones$strip(Object provider, Object chunk, CallbackInfoReturnable<Float> cir) {
        // provider.getType() == Level.OVERWORLD и центр чанка в полосе -> город не ставится
        if (/* provider.getType() == */ true /* Level.OVERWORLD */) {
            int chunkX = 0; // chunk.getX()
            int centreX = (chunkX << 4) + 8;
            int centreZ = (0 << 4) + 8;
            if (inStrip(centreX, centreZ)) {
                cir.setReturnValue(0.0F);
            }
        }
    }

    private static boolean inStrip(int x, int z) {
        // |depth| <= stripHalf (256) содержит каждую точку в 240 блоках от границы
        return Math.abs(WastelandZones.depth(x, z)) <= 256;
    }
}
