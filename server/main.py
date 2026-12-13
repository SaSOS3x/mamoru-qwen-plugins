#!/usr/bin/env python3
"""MCP-сервер "mamoru": навыки, инструменты и API системы навыков Mamoru.

Транспорты: stdio (по умолчанию) и streamable-http (MAMORU_TRANSPORT=streamable-http).
Навыки - единственный источник правды: server/skills/<name>/SKILL.md.
Разделение по агентам: server/agents/<agent>.json (qwen - активный, deepseek/claude - заглушки).

Безопасность: path-guard на именах навыков и references, subprocess только list-args,
без shell=True, cwd = папка навыка, нет arbitrary-exec. HTTP: bind 127.0.0.1,
Bearer-токен через MAMORU_TOKEN (обязателен для не-loopback bind).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

HERE = Path(__file__).resolve().parent
SK = Path(os.environ.get("MAMORU_SKILLS", HERE / "skills")).resolve()
AGENTS_DIR = HERE / "agents"
CAT_PATH = HERE / "catalog.json"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SCRIPT_TIMEOUT = 120
HARNESS_TIMEOUT = 600

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
EXEC_LOCAL = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)

mcp = FastMCP("mamoru")


def _load_catalog():
    return json.loads(CAT_PATH.read_text(encoding="utf-8"))


def _dir(name: str) -> Path:
    if not NAME.match(name or ""):
        raise ValueError(f"bad skill name: {name!r}")
    d = (SK / name).resolve()
    if not d.is_dir() or d.parent != SK:
        raise ValueError(f"unknown skill: {name}")
    return d


def _profile(agent: str) -> dict:
    if not NAME.match(agent or ""):
        raise ValueError(f"bad agent name: {agent!r}")
    p = AGENTS_DIR / f"{agent}.json"
    if not p.is_file():
        known = sorted(f.stem for f in AGENTS_DIR.glob("*.json"))
        raise ValueError(f"unknown agent: {agent}; known: {', '.join(known)}")
    return json.loads(p.read_text(encoding="utf-8"))


def _run(skill: str, script: str, args: list, timeout: int = SCRIPT_TIMEOUT) -> dict:
    d = _dir(skill)
    p = d / "scripts" / script
    if not p.is_file():
        return {"exit": 2, "reason": f"scripts/{script} отсутствует в навыке {skill}"}
    # stdin=DEVNULL обязателен: наследование stdin-пайпа MCP-сервера вешает
    # subprocess.run на Windows (проверено 2026-12-13, Python 3.14).
    try:
        r = subprocess.run([sys.executable, str(p), *args], cwd=d, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return {"exit": 2, "reason": f"timeout {timeout}s", "stdout": "", "stderr": ""}
    out = {"exit": r.returncode, "stdout": r.stdout[-8000:], "stderr": r.stderr[-4000:]}
    try:
        out["json"] = json.loads(r.stdout)
    except (ValueError, TypeError):
        pass
    return out


def _frontmatter(text: str) -> dict:
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if km:
            v = km.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            out[km.group(1)] = v
    return out


def _existing_path(path: str, kind: str) -> str:
    p = Path(path).expanduser().resolve()
    if kind == "dir" and not p.is_dir():
        raise ValueError(f"папка не найдена: {p}")
    if kind == "file" and not p.is_file():
        raise ValueError(f"файл не найден: {p}")
    return str(p)


# ---------------------------------------------------------------- tools: ядро

@mcp.tool(annotations=READ_ONLY)
def catalog() -> list:
    """Каталог навыков Mamoru: name, description, triggers, paths, harness_class, component.
    Первый шаг проводника: сопоставь задачу с triggers, затем get_skill(name)."""
    return _load_catalog()


@mcp.tool(annotations=READ_ONLY)
def get_skill(name: str, agent: str = "qwen") -> dict:
    """Тело навыка (SKILL.md) целиком. Следуй телу точно; не выдумывай содержимое.
    agent: qwen (активный), deepseek/claude - заглушки, вернут status=stub без тела."""
    prof = _profile(agent)
    d = _dir(name)
    if prof.get("status") != "active":
        return {"name": name, "agent": agent, "status": "stub", "body": None,
                "message": prof.get("message", "Адаптация под этого агента не реализована."),
                "profile": prof}
    text = (d / "SKILL.md").read_text(encoding="utf-8")
    return {"name": name, "agent": agent, "status": "ok",
            "frontmatter": _frontmatter(text), "body": text,
            "base_dir": str(d)}


@mcp.tool(annotations=READ_ONLY)
def get_reference(skill: str, file: str) -> str:
    """Файл из references/ навыка (плоское имя, без traversal)."""
    base = (_dir(skill) / "references").resolve()
    if not base.is_dir():
        raise ValueError(f"у навыка {skill} нет references/")
    if not re.match(r"^[A-Za-z0-9_.\-]+$", file or ""):
        raise ValueError("bad reference file name")
    p = (base / file).resolve()
    if p.parent != base or not p.is_file():
        raise ValueError("reference not found")
    return p.read_text(encoding="utf-8")


@mcp.tool(annotations=EXEC_LOCAL)
def run_harness(skill: str, mutate: bool = False) -> dict:
    """Харнесс навыка: exit 0 = проверено, 1 = провал, 2 = среда не готова.
    mutate=True гоняет сначала базовый прогон, затем --mutate; mutation_red=true
    означает, что мутация покраснила хотя бы одну проверку (красная мутация)."""
    d = _dir(skill)
    h = d / "scripts" / "harness.py"
    if not h.is_file():
        return {"exit": 2, "reason": "no harness", "mutation_red": None}

    def run(extra):
        try:
            r = subprocess.run([sys.executable, str(h), *extra], cwd=d, capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=HARNESS_TIMEOUT, stdin=subprocess.DEVNULL)
            return r.returncode, r.stdout[-8000:], r.stderr[-4000:]
        except subprocess.TimeoutExpired:
            return 2, "", f"timeout {HARNESS_TIMEOUT}s"

    code, out, err = run([])
    result = {"exit": code, "stdout": out, "stderr": err, "mutation_red": None}
    if mutate:
        mcode, mout, merr = run(["--mutate"])
        result["mutation_exit"] = mcode
        result["mutation_stdout"] = mout[-8000:]
        result["mutation_stderr"] = merr[-2000:]
        result["mutation_red"] = mcode == 1
    return result


@mcp.tool(annotations=READ_ONLY)
def agents() -> list:
    """Профили агентов: qwen - активный (навыки адаптированы под Qwen Code),
    deepseek и claude - заглушки до портирования."""
    return [_profile(p.stem) for p in sorted(AGENTS_DIR.glob("*.json"))]


# ------------------------------------------------------- tools: доменные обёртки

@mcp.tool(annotations=READ_ONLY)
def config_probe(game_dir: str, mod: str, key: str | None = None) -> dict:
    """Какой конфиг мода выиграет в game_dir (config/ vs defaultconfigs/ vs jar) и почему.
    Навык: neoforge-mod-configs. key - необязательный ключ для трассировки."""
    args = [_existing_path(game_dir, "dir"), mod]
    if key:
        args += ["--key", key]
    return _run("neoforge-mod-configs", "config_probe.py", args)


@mcp.tool(annotations=READ_ONLY)
def kubejs_lint(dir: str) -> dict:
    """Статические нарушения KubeJS 2101 в папке kubejs/ (Rhino-ловушки, устаревшие API).
    Навык: kubejs-neoforge-2101."""
    return _run("kubejs-neoforge-2101", "kubejs_lint.py", [_existing_path(dir, "dir")])


@mcp.tool(annotations=READ_ONLY)
def port_check(dir: str) -> dict:
    """Проверка папки сборки/мода на правила порта 1.20.1 Forge -> 1.21.1 NeoForge.
    Навык: modpack-port-neoforge."""
    return _run("modpack-port-neoforge", "port_check.py", [_existing_path(dir, "dir")])


@mcp.tool(annotations=READ_ONLY)
def quest_lint(dir: str) -> dict:
    """Проверка квестов (FTB Quests и др.) после порта сборки: ID, предметы, ссылки.
    Навык: modpack-port-neoforge."""
    return _run("modpack-port-neoforge", "quest_lint.py", [_existing_path(dir, "dir")])


@mcp.tool(annotations=READ_ONLY)
def journal_lint(path: str) -> dict:
    """Проверка дневника проекта (структура, размер, индекс решений). Навык: project-journal."""
    return _run("project-journal", "journal_compact.py", ["check", _existing_path(path, "file")])


@mcp.tool(annotations=EXEC_LOCAL)
def journal_compact(path: str, dry_run: bool = True) -> dict:
    """Сжатие дневника проекта с архивированием. dry_run=True (по умолчанию) - только план.
    Навык: project-journal."""
    args = ["compact", _existing_path(path, "file")]
    if dry_run:
        args.append("--dry-run")
    return _run("project-journal", "journal_compact.py", args)


@mcp.tool(annotations=READ_ONLY)
def spark_summary(profile: str, thread: str = "Server thread", top: int = 40) -> dict:
    """Сводка spark-профиля (JSON из spark_fetch): топ методов, inclusive time.
    Навык: tps-optimization-neoforge."""
    return _run("tps-optimization-neoforge", "spark_summary.py",
                [_existing_path(profile, "file"), "--thread", thread, "--top", str(top)])


@mcp.tool(annotations=READ_ONLY)
def spark_chains(profile: str, match: str, thread: str = "Server thread",
                 depth: int = 8, top: int = 20) -> dict:
    """Цепочки вызовов к методу (regex match по className.methodName) в spark-профиле.
    Навык: tps-optimization-neoforge."""
    return _run("tps-optimization-neoforge", "spark_chains.py",
                [_existing_path(profile, "file"), "--match", match,
                 "--thread", thread, "--depth", str(depth), "--top", str(top)])


@mcp.tool(annotations=READ_ONLY)
def check_text(path: str) -> dict:
    """Проверка текста для людей: канцелярит, длина предложений, термины. Навык: readable-docs."""
    return _run("readable-docs", "check_text.py", [_existing_path(path, "file")])


@mcp.tool(annotations=READ_ONLY)
def check_layout(docx: str) -> dict:
    """Проверка вёрстки docx-отчёта: отступы, интервалы, стили. Навык: readable-docs."""
    return _run("readable-docs", "check_layout.py", [_existing_path(docx, "file")])


@mcp.tool(annotations=READ_ONLY)
def env_probe(scan_dir: str = ".") -> dict:
    """Разведка среды Windows: python.exe, JDK, кодировки, PATH. Навык: windows-shell."""
    return _run("windows-shell", "env_probe.py", [_existing_path(scan_dir, "dir")])


@mcp.tool(annotations=READ_ONLY)
def analyze_batch(file: str) -> dict:
    """Статический анализ .bat/.cmd: ловушки cmd.exe, goto/call, скобки,DelayedExpansion.
    Навык: windows-shell."""
    return _run("windows-shell", "analyze_batch.py", [_existing_path(file, "file"), "--json"])


# ------------------------------------------------------------------- resources

@mcp.resource("mamoru://skills", mime_type="application/json")
def res_skills() -> str:
    """Каталог навыков Mamoru (JSON)."""
    return CAT_PATH.read_text(encoding="utf-8")


@mcp.resource("mamoru://agents", mime_type="application/json")
def res_agents() -> str:
    """Профили агентов (qwen активный; deepseek/claude заглушки)."""
    return json.dumps([_profile(p.stem) for p in sorted(AGENTS_DIR.glob("*.json"))],
                      ensure_ascii=False, indent=2)


@mcp.resource("mamoru://skill/{name}", mime_type="text/markdown")
def res_skill(name: str) -> str:
    return (_dir(name) / "SKILL.md").read_text(encoding="utf-8")


@mcp.resource("mamoru://skill/{name}/harness", mime_type="text/markdown")
def res_harness(name: str) -> str:
    d = _dir(name)
    text = (d / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"^## Harness\s*$.*", text, re.M | re.S)
    section = m.group(0) if m else "(секция ## Harness отсутствует)"
    has_script = (d / "scripts" / "harness.py").is_file()
    return f"{section}\n\nscripts/harness.py: {'есть' if has_script else 'НЕТ'}\n"


@mcp.resource("mamoru://ref/{name}/{file}", mime_type="text/plain")
def res_ref(name: str, file: str) -> str:
    return get_reference(name, file)


# --------------------------------------------------------------------- prompts

def _make_prompt(skill_name: str):
    def prompt(task: str) -> str:
        body = (_dir(skill_name) / "SKILL.md").read_text(encoding="utf-8")
        return f"{body}\n\n---\nTask: {task}"
    prompt.__name__ = f"mamoru_{skill_name.replace('-', '_')}"
    prompt.__doc__ = f"Навык {skill_name} целиком + задача. Вызов: /{prompt.__name__}"
    return prompt


for _entry in _load_catalog():
    mcp.prompt(name=f"mamoru_{_entry['name'].replace('-', '_')}")(_make_prompt(_entry["name"]))


@mcp.prompt(name="mamoru_harness")
def prompt_harness(skill: str) -> str:
    """Как проверить навык харнессом и красной мутацией."""
    d = _dir(skill)
    text = (d / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r"^## Harness\s*$.*", text, re.M | re.S)
    section = m.group(0) if m else "(секция ## Harness отсутствует)"
    return (f"Проверь навык {skill} харнессом.\n{section}\n\n"
            f"1. run_harness(skill='{skill}') - ожидай exit 0 (или exit 2, если среда не готова).\n"
            f"2. run_harness(skill='{skill}', mutate=True) - ожидай mutation_red=true.\n"
            f"Без красной мутации харнесс не считается харнессом (наследие test-mutations).\n"
            f"Task: проверь навык и доложи результат.")


# ---------------------------------------------------------------------- запуск

def _http_app():
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.responses import JSONResponse

    token = os.environ.get("MAMORU_TOKEN", "")
    app = mcp.streamable_http_app()
    if token:
        class Auth(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                if request.headers.get("authorization") != f"Bearer {token}":
                    return JSONResponse({"error": "unauthorized"}, status_code=401)
                return await call_next(request)
        app.add_middleware(Auth)
    return app


if __name__ == "__main__":
    transport = os.environ.get("MAMORU_TRANSPORT", "stdio")
    if transport == "streamable-http":
        import uvicorn
        host = os.environ.get("MAMORU_HOST", "127.0.0.1")
        port = int(os.environ.get("MAMORU_PORT", "8765"))
        if host != "127.0.0.1" and not os.environ.get("MAMORU_TOKEN"):
            print("MAMORU_TOKEN обязателен для не-loopback bind", file=sys.stderr)
            sys.exit(2)
        uvicorn.run(_http_app(), host=host, port=port)
    else:
        mcp.run(transport="stdio")
