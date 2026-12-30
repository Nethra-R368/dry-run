"""Three more ways into the same world: a pipe, a web server and MCP.

    python -m dryrun serve            POST /reset and POST /step, for agents in any language
    python -m dryrun mcp              the operator's desk as tools for Claude, Cursor and other MCP clients
"""
from __future__ import annotations

import json
import secrets
import sys
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

from .town import LEVELS
from .world import HANDBOOK, TOOLS, World

BIGGEST = 20_000  # bytes in one request
MOST = 500  # nights open at the same time


# ---------- pipe: used by dryrun.Night ----------
def pipe(level: str, shaped: bool) -> None:
    world = None
    for row in sys.stdin:
        ask = json.loads(row)
        if world is None or ask.get("reset"):
            world = World(level, shaped=shaped)
        if ask.get("reset"):
            answer = {"seen": world.reset()}
        else:
            seen, reward, done, info = world.step(ask.get("action"))
            answer = {"seen": seen, "reward": reward, "done": done, "info": info}
        print(json.dumps(answer), flush=True)


# ---------- web ----------
class Desk(BaseHTTPRequestHandler):
    nights: OrderedDict[str, World] = OrderedDict()
    lock = Lock()

    def do_GET(self) -> None:
        self._send(200, {"world": "Dry Run", "levels": LEVELS, "tools": TOOLS,
                         "how": "POST /reset {\"level\": \"easy\"}, then POST /step {\"session\": ..., \"action\": {\"tool\": ..., \"args\": {...}}} until done"})

    def do_POST(self) -> None:
        body = self._body()
        if body is None:
            return
        try:
            ask = json.loads(body or b"{}")
            if not isinstance(ask, dict):
                raise ValueError("send a JSON object")
            with self.lock:
                self._send(200, self._reset(ask) if self.path == "/reset" else self._step(ask) if self.path == "/step" else self._nothing())
        except (ValueError, RecursionError, KeyError) as problem:
            self._send(400, {"error": str(problem)})

    def _body(self) -> bytes | None:
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._send(400, {"error": "Content-Length is not a number"})
        return self.rfile.read(max(size, 0)) if size <= BIGGEST else self._send(413, {"error": f"at most {BIGGEST} bytes"})

    def _nothing(self):
        raise ValueError("there is only /reset and /step")

    def _reset(self, ask: dict) -> dict:
        world = World(ask.get("level", "easy"), shaped=ask.get("shaped") is True)
        key = secrets.token_hex(12)
        self.nights[key] = world
        while len(self.nights) > MOST:
            self.nights.popitem(last=False)
        return {"session": key, "observation": world.reset(), "reward": 0.0, "done": False}

    def _step(self, ask: dict) -> dict:
        world = self.nights.get(str(ask.get("session")))
        if world is None:
            raise ValueError("unknown session, start with /reset")
        seen, reward, done, info = world.step(ask.get("action"))
        if done:
            info = {**world.verdict().as_dict(), "secret": world.seed.hex()}
        return {"session": ask["session"], "observation": seen, "reward": reward, "done": done, "info": info}

    def _send(self, code: int, what: dict) -> None:
        body = json.dumps(what).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_) -> None: ...


def serve(port: int, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Desk)


# ---------- MCP over stdin and stdout ----------
class Mcp:
    """The Model Context Protocol, only as much of it as a set of tools needs."""

    VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
    FIRST = "new_night"
    DESK = [{"name": t["name"], "description": t["description"], "inputSchema": t["parameters"]} for t in TOOLS]

    def __init__(self, level: str) -> None:
        self.level, self.world = level, None
        start = {"name": "new_night", "description": "Begin a new night at the flood control room. Returns the handbook and what the first callers say.",
                 "inputSchema": {"type": "object", "properties": {"level": {"type": "string", "enum": list(LEVELS)}}, "additionalProperties": False}}
        self.tools = [start, *self.DESK]

    def answer(self, ask: dict) -> dict | None:
        method, params = ask.get("method"), ask.get("params") or {}
        if "id" not in ask:
            return None
        if method == "initialize":
            wants = params.get("protocolVersion")
            result = {"protocolVersion": wants if wants in self.VERSIONS else self.VERSIONS[0], "capabilities": {"tools": {}},
                      "serverInfo": {"name": "dry-run", "version": "1.0.0"}, "instructions": f"Call {self.FIRST} first.\n\n{HANDBOOK}"}
        elif method == "tools/list":
            result = {"tools": self.tools}
        elif method == "tools/call":
            text, bad = self.call(params.get("name"), params.get("arguments") or {})
            result = {"content": [{"type": "text", "text": text}], "isError": bad}
        elif method == "ping":
            result = {}
        else:
            return {"jsonrpc": "2.0", "id": ask["id"], "error": {"code": -32601, "message": f"no method {method}"}}
        return {"jsonrpc": "2.0", "id": ask["id"], "result": result}

    def call(self, name, args) -> tuple[str, bool]:
        if name == "new_night":
            level = args.get("level", self.level) if isinstance(args, dict) else self.level
            if level not in LEVELS:
                return f"level must be one of {', '.join(LEVELS)}", True
            self.world = World(level, shaped=False)
            seen = self.world.reset()
            return json.dumps({k: v for k, v in seen.items() if k != "tools"}, indent=1), False
        if self.world is None:
            return "Call new_night first.", True
        seen, _, done, _ = self.world.step({"tool": name, "args": args})
        if done:
            return json.dumps({"events": seen["events"], "judge": self.world.verdict().as_dict(), "secret": self.world.seed.hex()}, indent=1), False
        return json.dumps(seen), False


def mcp(level: str) -> None:
    desk = Mcp(level)
    for row in sys.stdin:
        try:
            ask = json.loads(row)
        except ValueError:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not JSON"}}), flush=True)
            continue
        for one in ask if isinstance(ask, list) else [ask]:
            reply = desk.answer(one) if isinstance(one, dict) else None
            if reply:
                print(json.dumps(reply), flush=True)
