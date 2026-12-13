// ZoneProbe - числовое доказательство правила зон (полная часть dev-run, только JDK).
// Упрощённая радиальная глубина (R - d)/L: проверяет 1-Lipschitz на парах точек и
// ширину полосы 2*half*L.Defaults из прозы: spacing 5000, radius 1500, wobble 0.20,
// lambda 1800 -> L ~ 1.88, ширина ~ 965. Полные ZoneTest (1.7M пар, jitter/wobble) и
// MainAll/ASM/E2E требуют jar'ы игры и живут за гейтом среды; это скромный JDK-subset.
public class ZoneProbe {
    static int radius = 1500;
    static double wobble = 0.20;
    static int lambda = 1800;

    static double L() {
        double rmax = radius * 1.25;
        return 1 + wobble * rmax * 3 * Math.sqrt(2) / lambda;
    }

    static double depth(long x, long z) {
        double d = Math.sqrt((double) (x * x + z * z));
        return (radius - d) / L();
    }

    public static void main(String[] args) {
        double L = L();
        java.util.Random r = new java.util.Random(42);
        boolean lip = true;
        for (int i = 0; i < 200000; i++) {
            long x1 = r.nextInt(20000) - 10000, z1 = r.nextInt(20000) - 10000;
            long x2 = r.nextInt(20000) - 10000, z2 = r.nextInt(20000) - 10000;
            double dd = Math.abs(depth(x1, z1) - depth(x2, z2));
            double dx = x1 - x2, dz = z1 - z2;
            double dist = Math.sqrt(dx * dx + dz * dz);
            if (dd > dist + 1e-9) { lip = false; break; }
        }
        double half = 256;
        double width = 2 * half * L;
        System.out.println("L=" + L + " width=" + width + " lipschitz=" + lip);
        boolean ok = lip && Math.abs(L - 1.88) < 0.05 && width > 900 && width < 1000;
        System.out.println(ok ? "PASS" : "FAIL");
        if (!ok) System.exit(1);
    }
}
