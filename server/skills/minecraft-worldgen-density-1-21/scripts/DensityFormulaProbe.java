// DensityFormulaProbe - числовая проверка формул рельефа (полная часть dev-run, JDK).
// По прозе: высота поверхности ~ 63.5 + 128*s; сжатие суши выше O: min(o, O + k*(o-O)),
// O = (y - 63.5)/128 - 0.50375. Полный офлайн-замер (RegistryDataLoader / RandomState /
// NoiseBasedChunkGenerator.getBaseHeight) требует JDK 21 + libraries инстанса и живёт
// за гейтом среды; это скромный JDK-subset формул.
public class DensityFormulaProbe {
    static double height(double s) { return 63.5 + 128 * s; }
    static double compress(double o, double O, double k) { return Math.min(o, O + k * (o - O)); }

    public static void main(String[] args) {
        boolean ok = true;
        ok &= Math.abs(height(0) - 63.5) < 1e-9;
        ok &= Math.abs(height(0.285) - 100) < 0.5;
        ok &= Math.abs(height(0.4) - 115) < 0.5;
        ok &= Math.abs(height(1.0) - 191.5) < 1e-9;
        double O = (115 - 63.5) / 128 - 0.50375; // y = 115
        double k = 0.4;
        ok &= Math.abs(compress(O, O, k) - O) < 1e-9;
        double o = O + 1.0;
        ok &= Math.abs(compress(o, O, k) - (O + k * 1.0)) < 1e-9;
        ok &= compress(o, O, k) < o;                 // сжатие выше O
        ok &= Math.abs(compress(O - 1.0, O, k) - (O - 1.0)) < 1e-9; // ниже O без изменений
        System.out.println("height(0.285)=" + height(0.285) + " height(0.4)=" + height(0.4));
        System.out.println(ok ? "PASS" : "FAIL");
        if (!ok) System.exit(1);
    }
}
