"""Smoke test: start the MCP server over stdio, call ping and detect_mismatches."""

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from specmismatch.synthetic import generate_project, make_variant, oracle_facts


async def main() -> None:
    params = StdioServerParameters(command=sys.executable,
                                   args=["-m", "specmismatch.mcp_server.server"])
    async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
        await session.initialize()
        tools = await session.list_tools()
        print("tools:", [t.name for t in tools.tools])
        print("ping:", (await session.call_tool("ping", {})).content[0].text)
        spec = generate_project(0)
        facts = [f.model_dump(mode="json")
                 for f in oracle_facts(spec.project_id, make_variant(spec, "dimension_conflict"))]
        res = await session.call_tool("detect_mismatches", {"facts": facts})
        found = json.loads(res.content[0].text) if res.content else []
        print("findings:", [(f["type"], f["subject"]) for f in (found if isinstance(found, list) else [found])])


if __name__ == "__main__":
    asyncio.run(main())
