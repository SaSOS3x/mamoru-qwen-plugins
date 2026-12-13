// RhinoProbe - офлайн-проверка на настоящем Rhino из инстанса (полная часть dev-run).
// Компилируется против mods/rhino-*.jar; оценивает чистый JS (let/const/стрелки/шаблонные
// строки), который KubeJS 2101 / Rhino 2101.2.8 поддерживает. НЕ проверяет Java-interop
// (перегрузки/числа) - для этого нужен полноценный раннер с моками KubeJS (см. прозу).
// Не проверено на машине порта (нет Rhino jar); запускается только при готовой среде.
import org.mozilla.javascript.Context;
import org.mozilla.javascript.Scriptable;

public class RhinoProbe {
    public static void main(String[] args) {
        Context cx = Context.enter();
        try {
            cx.setOptimizationLevel(-1);
            Scriptable scope = cx.initStandardObjects();
            String probe = "let x = 5; const f = (n) => `v=${n}`; if (f(x) !== 'v=5') throw 'bad'; 'PROBE_OK';";
            Object r = cx.evaluateString(scope, probe, "probe", 1, null);
            System.out.println(String.valueOf(r));
            if (!"PROBE_OK".equals(String.valueOf(r))) {
                System.exit(1);
            }
        } catch (Throwable t) {
            System.out.println("PROBE_FAIL " + t);
            System.exit(1);
        } finally {
            Context.exit();
        }
    }
}
