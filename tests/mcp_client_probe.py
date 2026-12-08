"""Drive the server with the reference MCP Python SDK (run by tests/test_mcp.py when `mcp` is installed)."""
import asyncio
import os
import sys

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

MEMORY = sys.argv[1]


def attr(obj, *names):
    """The SDK renamed result fields between releases (protocolVersion / protocol_version)."""
    for name in names:
        if hasattr(obj, name):
            return getattr(obj, name)
    raise AttributeError(names)


async def main():
    params = StdioServerParameters(command=sys.executable, args=["-m", "mnemonic_relay", "serve", MEMORY], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as s:
            init = await s.initialize()
            info = attr(init, "serverInfo", "server_info")
            print("protocol:", attr(init, "protocolVersion", "protocol_version"), "| server:", info.name, info.version)
            tools = await s.list_tools()
            print("tools:", [t.name for t in tools.tools])
            r = await s.call_tool("relay_search", {"query": "smallest test decision", "limit": 2})
            sc = attr(r, "structuredContent", "structured_content")
            print("search top:", sc["matches"][0]["id"], round(sc["matches"][0]["score"], 6), "| isError:", attr(r, "isError", "is_error"))
            r = await s.call_tool("relay_get", {"id": "r03"})
            print("get r03:", attr(r, "structuredContent", "structured_content")["record"]["title"])
            res = await s.list_resources()
            rr = await s.read_resource(res.resources[1].uri)
            print("read:", rr.contents[0].text[:40])
            await s.send_ping()
            print("ping ok")


asyncio.run(main())
