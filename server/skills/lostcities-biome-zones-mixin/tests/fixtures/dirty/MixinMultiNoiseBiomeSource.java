package example.terrain.mixin;

// Грязная фикстура: RETURN (мёртв в модпаке), priority 1000 (позже Biolith/TerraBlender),
// нет cancellable, нет guard повторного входа.
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = net.minecraft.world.level.biome.MultiNoiseBiomeSource.class, priority = 1000)
public abstract class MixinMultiNoiseBiomeSource extends net.minecraft.world.level.biome.BiomeSource {
    @Inject(method = "getNoiseBiome(IIILnet/minecraft/world/level/biome/Climate$Sampler;)Lnet/minecraft/core/Holder;",
            at = @At("RETURN"))
    private void zones$getNoiseBiome(int q, int y, int z, Object sampler, CallbackInfoReturnable<Object> cir) {
        int blockX = q * 4;
        cir.setReturnValue(cir.getReturnValue());
    }
}
