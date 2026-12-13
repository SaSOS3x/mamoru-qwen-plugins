package example.terrain;

// Чистая функция зон: seed, x, z. Иллюстративная фикстура (не полный мод).
// Кэш per-cell потокобезопасен (worker threads C2ME).
import java.util.concurrent.ConcurrentHashMap;

public final class WastelandZones {
    // config values
    static int spacing = 5000;          // квадратные ячейки, угол в origin
    static int radius = 1500;           // capped at spacing / 3
    static double jitter = 0.30;        // +-0.30 cell
    static double wobble = 0.20;        // edge wobble, one smoothstep value-noise octave
    static int lambda = 1800;
    static int spawnExclusion = 2500;   // зона ближе 2500 к origin отбрасывается (spawn)

    // L = 1 + wobble * rmax * 3*sqrt(2) / lambda  -> глубина 1-LIPSCHITZ
    static double lipschitzL() {
        double rmax = radius * 1.25;
        return 1 + wobble * rmax * 3 * Math.sqrt(2) / lambda;
    }

    static final ConcurrentHashMap<Long, Object> CELL_CACHE = new ConcurrentHashMap<>();

    // seed: ServerAboutToStartEvent -> getServer().getWorldData().worldGenOptions().seed()
    static long seed;
    public static void onServerAboutToStart(Object event /* ServerAboutToStartEvent */) {
        seed = /* getServer().getWorldData().worldGenOptions().seed() */ 0L;
        CELL_CACHE.clear();
    }
    // clear on ServerStoppedEvent
    public static void onServerStopped(Object event /* ServerStoppedEvent */) {
        CELL_CACHE.clear();
        seed = 0L;
    }

    // signed depth (R(p) - d) / L; sentinels DEEP / FAR far from every zone.
    public static double depth(long x, long z) {
        double L = lipschitzL();
        double r = radius;
        double d = Math.sqrt((double) (x * x + z * z));
        return (r - d) / L;
    }
}
