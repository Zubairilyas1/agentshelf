"""Local, fictional Lab websites served on separate loopback ports."""
from __future__ import annotations

import json
import logging
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from src.schemas import AI_CRAWLERS

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "lab" / "sites.json"
_SERVERS: dict[int, ThreadingHTTPServer] = {}
_LOCK = threading.Lock()


def _handler(folder: Path, delay_ms: int) -> type[SimpleHTTPRequestHandler]:
    class LabHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, directory=str(folder), **kwargs)

        def translate_path(self, path: str) -> str:
            requested = urlsplit(path).path
            if requested == "/":
                requested = "/index.html"
            if any(token.lower() in self.headers.get("User-Agent", "").lower() for token in AI_CRAWLERS):
                page = folder / requested.lstrip("/")
                agent_page = page.with_name(page.stem + ".agent" + page.suffix)
                if agent_page.is_file():
                    requested = "/" + agent_page.relative_to(folder).as_posix()
            target = (folder / requested.lstrip("/")).resolve()
            if not target.is_relative_to(folder.resolve()):
                return str(folder / "__invalid_path__")
            return str(target)

        def do_GET(self) -> None:
            if delay_ms:
                import time

                time.sleep(delay_ms / 1000)
            super().do_GET()

        def log_message(self, format: str, *args: object) -> None:
            logger.debug("lab: " + format, *args)

    return LabHandler


def ensure_running() -> None:
    """Start every registered site once in this process."""
    entries = json.loads(REGISTRY.read_text(encoding="utf-8"))
    with _LOCK:
        for entry in entries:
            port = int(entry["port"])
            if port in _SERVERS:
                continue
            folder = (ROOT / "lab" / "sites" / entry["folder"]).resolve()
            if not folder.is_dir():
                raise FileNotFoundError(f"Lab site folder missing: {folder}")
            server = ThreadingHTTPServer(("127.0.0.1", port), _handler(folder, int(entry.get("delay_ms", 0))))
            server.daemon_threads = True
            threading.Thread(target=server.serve_forever, daemon=True, name=f"lab-{port}").start()
            _SERVERS[port] = server
            logger.info("Lab site %s on 127.0.0.1:%s", entry["folder"], port)


if __name__ == "__main__":
    import time

    ensure_running()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        for server in _SERVERS.values():
            server.shutdown()
