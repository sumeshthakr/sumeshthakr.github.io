import sys
from pathlib import Path
from uuid import uuid4

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.types import Command

from .graph import build, llm
from .rules import rules

NAMES = ("readme.md", "readme.rst", "readme.txt", "readme")


async def check(repo, model=None, approve=None, python=sys.executable):
    root = Path(repo)
    readme = next((p for p in sorted(root.iterdir()) if p.name.lower() in NAMES), None)
    if not readme:
        raise FileNotFoundError(f"No README in {root}")
    args = ["-m", "claimcheck.server", str(root), "--python", python] + (["--allow-run"] if approve else [])
    client = MultiServerMCPClient({"repo": {"transport": "stdio", "command": sys.executable, "args": args}})
    async with client.session("repo") as s:
        tools = await load_mcp_tools(s)
        app = build(tools, *(llm(model, tools) if model else rules(tools)))
        cfg = {
            "run_name": "claimcheck",
            "metadata": {"repo": root.resolve().name},
            "configurable": {"thread_id": uuid4().hex},
            "max_concurrency": 4,
            "recursion_limit": 60,
        }
        out = await app.ainvoke({"readme": readme.read_text("utf-8", "replace"), "name": readme.name}, cfg)
        while out.get("__interrupt__"):
            yes = {i.id: approve(i.value) for i in out["__interrupt__"]}
            out = await app.ainvoke(Command(resume=yes), cfg)
    return sorted(out.get("results", []), key=lambda r: r["line"])
