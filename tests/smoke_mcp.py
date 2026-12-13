#!/usr/bin/env python3
"""smoke_mcp.py - end-to-end проверка MCP-сервера mamoru по stdio настоящим MCP-клиентом.

Запуск: python tests/smoke_mcp.py [--with-harness]
Проверяет: initialize, tools/list (ядро + доменные), resources/list + templates,
prompts/list (16+1), catalog, get_skill, agents (qwen active, deepseek/claude stub),
get_skill(agent=deepseek) -> stub, path-guard (traversal отклонён),
resources/read, prompts/get. С --with-harness: run_harness(project-journal) exit 0
и run_harness(mutate=True) mutation_red=true.
"""
import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(name)


async def main(with_harness: bool):
    params = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "server" / "main.py")],
        env={**os.environ, "MAMORU_SKILLS": str(ROOT / "server" / "skills")},
        cwd=str(ROOT),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            check("initialize", init.serverInfo.name == "mamoru", init.serverInfo.name)

            tools = await session.list_tools()
            tnames = {t.name for t in tools.tools}
            core = {"catalog", "get_skill", "get_reference", "run_harness", "agents"}
            domain = {"config_probe", "kubejs_lint", "port_check", "quest_lint",
                      "journal_lint", "journal_compact", "spark_summary", "spark_chains",
                      "check_text", "check_layout", "env_probe", "analyze_batch"}
            check("tools: ядро", core <= tnames, str(core - tnames))
            check("tools: доменные", domain <= tnames, str(domain - tnames))
            ro = [t.name for t in tools.tools
                  if t.annotations and t.annotations.readOnlyHint]
            check("annotations: readOnly на чтении",
                  {"catalog", "get_skill", "get_reference"} <= set(ro))

            res = await session.list_resources()
            ruri = {str(r.uri) for r in res.resources}
            check("resources: skills/agents",
                  {"mamoru://skills", "mamoru://agents"} <= ruri, str(ruri))
            templates = await session.list_resource_templates()
            turi = {t.uriTemplate for t in templates.resourceTemplates}
            check("resources: templates",
                  {"mamoru://skill/{name}", "mamoru://skill/{name}/harness",
                   "mamoru://ref/{name}/{file}"} <= turi, str(turi))

            prompts = await session.list_prompts()
            pnames = {p.name for p in prompts.prompts}
            check("prompts: 16 навыков + harness", len(pnames) >= 17
                  and "mamoru_harness" in pnames
                  and "mamoru_project_journal" in pnames, str(len(pnames)))

            cat = await session.call_tool("catalog", {})
            entries = _json(cat)
            check("catalog: 16 навыков", isinstance(entries, list) and len(entries) == 16,
                  str(type(entries)))

            sk = await session.call_tool("get_skill", {"name": "project-journal"})
            body = _json(sk)
            check("get_skill: тело + frontmatter",
                  isinstance(body, dict) and body.get("status") == "ok"
                  and "## Harness" in body.get("body", ""), str(body)[:200])

            ag = _json(await session.call_tool("agents", {}))
            statuses = {a["agent"]: a["status"] for a in ag} if isinstance(ag, list) else {}
            check("agents: qwen active, deepseek/claude stub",
                  statuses == {"qwen": "active", "deepseek": "stub", "claude": "stub"},
                  str(statuses))
            stub = _json(await session.call_tool("get_skill",
                                                 {"name": "project-journal", "agent": "deepseek"}))
            check("get_skill(deepseek): stub без тела",
                  isinstance(stub, dict) and stub.get("status") == "stub"
                  and stub.get("body") is None)

            bad = await session.call_tool("get_reference",
                                          {"skill": "project-journal", "file": "../../main.py"})
            check("path-guard: traversal отклонён", bad.isError)
            bad2 = await session.call_tool("get_skill", {"name": "../evil"})
            check("path-guard: имя навыка", bad2.isError)

            r = await session.read_resource("mamoru://skill/project-journal")
            check("resources/read: skill", "## Harness" in r.contents[0].text)
            p = await session.get_prompt("mamoru_project_journal", {"task": "тест"})
            check("prompts/get: тело + Task", "Task: тест" in p.messages[0].content.text)

            if with_harness:
                h = _json(await session.call_tool("run_harness", {"skill": "project-journal"}))
                check("run_harness: exit 0", isinstance(h, dict) and h.get("exit") == 0,
                      str(h)[:300])
                hm = _json(await session.call_tool("run_harness",
                                                   {"skill": "project-journal", "mutate": True}))
                check("run_harness: mutation_red",
                      isinstance(hm, dict) and hm.get("mutation_red") is True, str(hm)[:300])

            if "--with-domain" in sys.argv:
                kj = ROOT / "server" / "skills" / "kubejs-neoforge-2101" / "tests" / "fixtures"
                clean = _json(await session.call_tool("kubejs_lint", {"dir": str(kj / "clean")}))
                check("kubejs_lint: чистая фикстура exit 0",
                      isinstance(clean, dict) and clean.get("exit") == 0, str(clean)[:300])
                dirty = _json(await session.call_tool("kubejs_lint", {"dir": str(kj / "dirty")}))
                ok = (isinstance(dirty, dict) and dirty.get("exit") == 1
                      and isinstance(dirty.get("json"), dict)
                      and len(dirty["json"].get("violations", [])) > 0)
                check("kubejs_lint: грязная фикстура exit 1 + violations", ok, str(dirty)[:300])
                jl = _json(await session.call_tool("journal_lint", {
                    "path": str(ROOT / "server" / "skills" / "project-journal"
                                / "tests" / "fixtures" / "journal_summary.md")}))
                check("journal_lint: фикстура exit 0",
                      isinstance(jl, dict) and jl.get("exit") == 0, str(jl)[:300])

            if "--with-lab" in sys.argv:
                idx = _json(await session.call_tool("lab_index", {}))
                names = {e["name"] for e in idx} if isinstance(idx, list) else set()
                check("lab_index: журналы разработки",
                      {"skill-forge", "project-journal", "agent-delegation"} <= names,
                      str(sorted(names))[:300])
                lab = _json(await session.call_tool("get_lab_journal", {"name": "skill-forge"}))
                check("get_lab_journal: журнал skill-forge",
                      isinstance(lab, dict) and "анализ" in lab.get("journal", ""),
                      str(lab)[:200])
                laba = _json(await session.call_tool("get_lab_journal",
                                                     {"name": "agent-delegation", "archive": True}))
                check("get_lab_journal: архив agent-delegation",
                      isinstance(laba, dict) and bool(laba.get("archive")), str(laba)[:200])
                lr = await session.read_resource("mamoru://lab/project-journal")
                check("resources/read: lab", "Дневник" in lr.contents[0].text
                      or "проект" in lr.contents[0].text.lower())
                badlab = await session.call_tool("get_lab_journal", {"name": "../../server"})
                check("path-guard: lab traversal отклонён", badlab.isError)
    return 1 if fails else 0


def _json(result):
    import json
    if result.isError:
        return None
    parsed = []
    for c in result.content:
        if c.type == "text":
            try:
                v = json.loads(c.text)
            except ValueError:
                v = c.text
            if isinstance(v, dict) and set(v) == {"result"}:
                v = v["result"]
            parsed.append(v)
    if not parsed:
        return None
    if len(parsed) == 1:
        return parsed[0]
    return parsed  # FastMCP отдаёт список как несколько text-блоков


if __name__ == "__main__":
    sys.exit(asyncio.run(main("--with-harness" in sys.argv)))
