#!/usr/bin/env python3
"""paths_gate - paths-гейт навыка neoforge-client-hud.

Навык активируется только на клиентских путях рендера (HUD/gui/screen/render/overlay под
client/, либо gui-текстуры assets/<ns>/textures/gui/). Серверные/common/data пути и
клиентские не-рендер пути (например client/ClientConfig.java) НЕ активируют навык.

CLI:  python scripts/paths_gate.py <paths_file>
  <paths_file> - текст: один путь на строку (пустые строки и # комментарии игнорируются).
Вывод: JSON {"results":[{"path","match"}]}. Коды: 0 = классифицировано, 2 = ошибка использования.
"""
import json
import re
import sys
from pathlib import Path

RENDER_SEGMENTS = {"hud", "gui", "screen", "render", "overlay"}
RENDER_FILE_RE = re.compile(r"(Hud|Screen|Renderer|Overlay)\.java$")
GUI_TEXTURE_RE = re.compile(r"assets/[^/]+/textures/gui/")


def client_render(path):
    p = path.replace("\\", "/").strip()
    is_client = "/client/" in p or p.startswith("client/")
    segs = p.split("/")
    is_render = any(s in RENDER_SEGMENTS for s in segs) or bool(RENDER_FILE_RE.search(p))
    is_gui_texture = bool(GUI_TEXTURE_RE.search(p))
    return bool((is_client and is_render) or is_gui_texture)


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"error": "usage: python scripts/paths_gate.py <paths_file>"}))
        return 2
    f = Path(argv[1])
    if not f.is_file():
        print(json.dumps({"error": "not a file: %s" % f}))
        return 2
    results = []
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        results.append({"path": line, "match": client_render(line)})
    print(json.dumps({"results": results}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
