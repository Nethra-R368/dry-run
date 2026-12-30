"""One night, one try: the world's side when a harness such as Harbor runs the show.

    python -m dryrun night --level hard --receipt /night/receipt.json

The agent sits in another container and reaches this one only over the network. GET / shows the desk, POST /act does
one thing, and /mcp offers the same desk as MCP tools. There is no way to start again. The receipt is written here, on
the world's side, after every action, so it is there even when the agent stops halfway.
"""
from __future__ import annotations

import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from .doors import Desk, Mcp
from .exam import LONG, _result, receipt
from .world import World

OVER = {"from": "room", "text": "The night is over. Nothing can be changed any more."}


class Shift:
    """The one night, and everything that was done in it."""

    def __init__(self, level: str, path: str | Path, seed: bytes | None = None) -> None:
        self.world, self.path, self.lock = World(level, seed, shaped=False), Path(path), Lock()
        self.first = self.seen = self.world.reset()
        self.actions: list[str] = []
        self._write()

    def look(self) -> dict:
        """The whole desk: the handbook, the lines, the cards, the boats and everything said so far. It costs no step."""
        so_far = [{"step": e["step"], "tool": e["tool"], "args": e["args"], **e["reply"]} for e in self.world.events]
        return {**self.first, **self.seen, "over": self.world.done, "so_far": so_far}

    def act(self, action: str) -> dict:
        with self.lock:
            if self.world.done:
                return {**self.seen, "events": [OVER], "over": True}
            self.actions.append(action[:LONG])
            self.seen = self.world.step(self.actions[-1])[0]
            self._write()
            return {**self.seen, "over": self.world.done}

    def _write(self) -> None:
        night = _result(self.world, self.world.seed, self.actions, None if self.world.done else "the night was not finished")
        fresh = self.path.with_suffix(".new")
        fresh.write_text(json.dumps(receipt("one night", [night]), indent=1), encoding="utf-8")
        fresh.replace(self.path)


class Tools(Mcp):
    """The desk for MCP clients, without a tool that begins a new night."""

    FIRST = "look"

    def __init__(self, shift: Shift) -> None:
        self.shift = shift
        self.tools = [{"name": "look", "description": "Look at the whole desk: the phone lines, the cards, the boats and everything said so far. It costs no step.",
                       "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}, *self.DESK]

    def call(self, name, args) -> tuple[str, bool]:
        if name == "look":
            return json.dumps({k: v for k, v in self.shift.look().items() if k != "tools"}, indent=1), False
        return json.dumps(self.shift.act(json.dumps({"tool": name, "args": args}))), False


class Door(Desk):
    shift: Shift
    mcp: Tools

    def do_GET(self) -> None:
        self._send(405, {"error": "POST only"}) if self.path == "/mcp" else self._send(200, self.shift.look())

    def do_POST(self) -> None:
        body = self._body()
        if body is None:
            return
        if self.path == "/act":
            return self._send(200, self.shift.act(body.decode("utf-8", "replace")))
        if self.path != "/mcp":
            return self._send(404, {"error": "there is only GET /, POST /act and POST /mcp"})
        try:
            ask = json.loads(body)
            replies = [r for r in (self.mcp.answer(one) for one in (ask if isinstance(ask, list) else [ask])) if r]
        except (ValueError, RecursionError, AttributeError):
            return self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not a JSON-RPC message"}})
        if replies:
            return self._send(200, replies if isinstance(ask, list) else replies[0])
        self.send_response(202)  # a notification gets no answer
        self.send_header("Content-Length", "0")
        self.end_headers()


def open_door(shift: Shift, port: int, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), type("Door", (Door,), {"shift": shift, "mcp": Tools(shift)}))
