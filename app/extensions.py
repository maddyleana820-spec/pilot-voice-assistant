"""Opt-in voice aliases for trusted, locally configured MCP servers."""
import asyncio
import json
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

CONFIG = Path(__file__).resolve().with_name("connections.json")


def aliases():
    if not CONFIG.is_file():
        return {}
    entries=json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    if not isinstance(entries,dict):
        raise ValueError("Use an object of voice aliases.")
    return entries


async def invoke(item):
    # Only the local configuration can choose a program, tool, or arguments.
    program=item["program"]
    if program=="@python":
        program=str(Path(sys.executable).with_name("python.exe")) if sys.platform=="win32" else sys.executable
    if not Path(program).is_absolute():
        raise ValueError("Use an absolute program path.")
    args=item.get("args",[])
    params=StdioServerParameters(command=program,args=args)
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            tools=await client.list_tools()
            if not any(t.name==item["tool"] for t in tools.tools):
                return "That tool isn't available."
            result=await client.call_tool(item["tool"],item.get("arguments",{}))
            if result.isError:
                return "The connected tool reported a problem."
            return (" ".join(c.text for c in result.content if c.type=="text")[:800]
                    or "No text returned by the connected tool.")


async def run(item):
    try:
        return await asyncio.wait_for(invoke(item),timeout=35)
    except Exception:
        return "I couldn't verify the result. Check the connected app before trying again."
