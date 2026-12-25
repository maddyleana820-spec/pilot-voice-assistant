"""Local MCP server. Only the dedicated Library directory is indexed."""
from pathlib import Path
import sqlite3
import re
import shutil
import time

ROOT = Path(__file__).resolve().parent / "Library"
STOP = set("the and for but can you how what was are that this not have about tell from with when where does did know could would should please notes search library pilot hey".split())


class Index:
    def __init__(self, root):
        self.root = root
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("create virtual table pages using fts5(source, body, tokenize='porter unicode61')")
        self.files = {}

    def refresh(self):
        seen = {}
        # A link to another folder is refused. The folders above it may have short names, such as RUNNER~1.
        if self.root.exists() and self.root.resolve() == self.root.parent.resolve()/self.root.name:
            for p in self.root.iterdir():
                if p.suffix.lower() not in (".txt", ".md") or p.is_symlink() or not p.is_file():
                    continue
                stat = p.stat()
                if stat.st_size <= 2_000_000:
                    seen[p] = (stat.st_size, stat.st_mtime_ns)
        if seen == self.files:
            return
        with self.db:
            self.db.execute("delete from pages")
            for p in seen:
                words = p.read_text(encoding="utf-8-sig", errors="replace").split()
                for i in range(0, len(words), 105):
                    self.db.execute("insert into pages values(?,?)",
                                    (p.name, " ".join(words[i:i+130])))
        self.files = seen

    def search(self, query):
        self.refresh()
        terms = [w for w in re.findall(r"\w+", query.lower()) if w not in STOP and len(w)>1][:18]
        if not terms:
            return ""
        expression = " OR ".join(f'"{w}"' for w in terms)
        rows = self.db.execute("select source, body from pages where pages match ? order by rank limit 3",
                               (expression,))
        return "\n".join(f"{name} | {body[:650]}" for name, body in rows)


def system_status():
    import psutil
    ram = psutil.virtual_memory()
    disk = shutil.disk_usage(ROOT.parent)
    try:
        battery = psutil.sensors_battery()
    except (OSError, NotImplementedError):
        battery = None
    return (f"Local time {time.strftime('%H:%M on %A %B %d')}. "
            f"CPU usage {psutil.cpu_percent(interval=0.1)} percent. "
            f"RAM used {ram.percent} percent. Free disk space {disk.free//2**30} GiB. "
            + (f"Battery {battery.percent:.0f} percent." if battery else "Battery status unavailable."))


if __name__ == "__main__":
    from mcp.server.fastmcp import FastMCP
    server = FastMCP("Pilot")
    index = Index(ROOT)

    @server.tool()
    async def search_notes(query: str) -> str:
        """Retrieve matching passages from the user's local notes."""
        return index.search(query) or "No matching passages."

    from organizer import add_task, complete_task, list_tasks, find_files, save_note
    from accounts import brief
    from everyday import TOOLS
    for function in (system_status, add_task, complete_task, list_tasks, find_files, save_note, brief, *TOOLS):
        server.tool()(function)
    server.run(transport="stdio")
