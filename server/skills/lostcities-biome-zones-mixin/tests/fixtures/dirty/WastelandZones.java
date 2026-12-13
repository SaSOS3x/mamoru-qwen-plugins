package example.terrain;

// Грязная фикстура: непотокобезопасный кэш, нет очистки, нет spawn-исключения.
import java.util.HashMap;

public final class WastelandZones {
    static int spacing = 5000;
    static int radius = 1500;
    static double wobble = 0.20;
    static int lambda = 1800;
    static double lipschitzL() { return 1 + wobble * radius * 1.25 * 3 * Math.sqrt(2) / lambda; }
    static final HashMap<Long, Object> CELL_CACHE = new HashMap<>();
    static long seed;
    public static void onServerAboutToStart(Object event /* ServerAboutToStartEvent */) { seed = 0L; }
    public static double depth(long x, long z) { return (radius - Math.sqrt((double)(x*x+z*z))) / lipschitzL(); }
}
