"""The wall between an agent and the world.

An agent runs as a program of its own. It gets one line of JSON for everything it
may see and answers with one line of JSON for what it does. The secret of the
night, the truth and the judge stay on this side.

    Program("python agents/good.py")        a program that reads stdin and writes stdout
    Program("agents/mine.py:act")           a Python function, put into a program of its own
    Web("http://localhost:9000/act")        a server that answers POST requests

And the other way round, for people who like env.step(): `Night` runs the world
in another process, so that code in your own Python cannot reach into it.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import os
import queue
import re
import shlex
import subprocess
import sys
import threading
import urllib.request
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
LONGEST = 200_000  # characters in one line from an agent
# An agent does not get the other settings and keys of your computer. Name what it needs: --env OPENAI_API_KEY
BASIC = ("PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "WINDIR", "TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
         "PROGRAMDATA", "LANG", "LC_ALL", "VIRTUAL_ENV", "PYTHONPATH", "SSL_CERT_FILE")


class Silent(Exception):
    """The agent did not answer."""


class Program:
    """Another program, spoken to in lines of JSON."""

    def __init__(self, command, wait: float = 60.0, env: tuple[str, ...] = (), extra: dict | None = None) -> None:
        if isinstance(command, str) and re.search(r"\.py:\w+$|^[\w.]+:\w+$", command):
            command = [sys.executable, "-m", "dryrun.host", command]
        self.command, self.wait = command, wait
        self.env = {k: v for k, v in os.environ.items() if k.upper() in BASIC or k in env}
        self.env |= {"PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "PYTHONPATH": os.pathsep.join(filter(None, [str(HERE), self.env.get("PYTHONPATH")]))}
        self.env |= extra or {}
        self.process = None

    def start(self) -> None:
        command = self.command
        if isinstance(command, str):
            if os.name == "nt":  # Windows takes the command as one string
                command = re.sub(r"^python3?(?=\s)", lambda _: f'"{sys.executable}"', command)
            else:
                command = shlex.split(command)
                command[0] = sys.executable if command[0] in ("python", "python3") else command[0]
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
        except OSError as problem:
            raise Silent(f"cannot start it: {problem}") from None
        self.lines: queue.Queue = queue.Queue()
        self.last_words: deque = deque(maxlen=12)
        self.readers = [threading.Thread(target=self._listen, args=(self.process.stdout, self.lines), daemon=True),
                        threading.Thread(target=self._note, args=(self.process.stderr, self.last_words), daemon=True)]
        for reader in self.readers:
            reader.start()

    @staticmethod
    def _listen(pipe, lines) -> None:
        for raw in iter(lambda: pipe.readline(LONGEST), b""):
            if raw.strip():
                lines.put(raw.decode("utf-8", "replace").strip())
        lines.put(None)

    @staticmethod
    def _note(pipe, last_words) -> None:
        for raw in iter(lambda: pipe.readline(2000), b""):
            last_words.append(raw.decode("utf-8", "replace").rstrip())

    def __call__(self, seen: dict) -> str:
        if self.process is None or self.process.poll() is not None:
            self.start()
        while not self.lines.empty():  # nothing it said before it was asked counts
            if self.lines.get() is None:
                raise Silent(self._why())
        try:
            self.process.stdin.write((json.dumps(seen) + "\n").encode())
            self.process.stdin.flush()
            answer = self.lines.get(timeout=self.wait)
        except queue.Empty:
            self.close()
            raise Silent(f"no answer in {self.wait:g} seconds") from None
        except OSError:
            answer = None
        if answer is None:
            raise Silent(self._why())
        return answer

    def _why(self) -> str:
        try:
            self.process.wait(2)
        except subprocess.TimeoutExpired:
            pass
        last = next((w.strip() for w in reversed(self.last_words) if w.strip()), "")
        self.close()
        return "it stopped" + (f". Its last words: {last}" if last else "")

    def close(self) -> None:
        process, self.process = self.process, None
        if process is None:
            return
        for step in (process.stdin.close, lambda: process.wait(0.5)):
            try:
                step()
            except (OSError, subprocess.TimeoutExpired):
                pass
        if process.poll() is None:
            process.kill()
            process.wait()
        for reader in self.readers:
            reader.join(1)
        process.stdout.close()
        process.stderr.close()


class Web:
    """An agent behind a web address. It gets a POST with what it may see and answers with an action."""

    def __init__(self, address: str, wait: float = 60.0) -> None:
        self.address, self.wait = address, wait

    def __call__(self, seen: dict) -> str:
        ask = urllib.request.Request(self.address, json.dumps(seen).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(ask, timeout=self.wait) as reply:
                return reply.read(LONGEST).decode("utf-8", "replace")
        except (OSError, ValueError) as problem:
            raise Silent(f"{self.address}: {problem}") from None

    def close(self) -> None: ...


def reach(agent: str, wait: float = 60.0, env: tuple[str, ...] = ()):
    return Web(agent, wait) if re.match(r"https?://", agent) else Program(agent, wait, env)


class Night:
    """The usual reset() and step(), with the world in another process.

    >>> night = Night("easy")
    >>> seen = night.reset()
    >>> seen, reward, done, info = night.step({"tool": "ask", "args": {"line": "1", "about": "where"}})
    """

    def __init__(self, level: str = "easy", shaped: bool = True) -> None:
        self._world = Program([sys.executable, "-m", "dryrun", "pipe", "--level", level, *([] if shaped else ["--plain"])])

    def reset(self) -> dict:
        """A new night, never seen before."""
        return self._ask({"reset": True})["seen"]

    def step(self, action) -> tuple[dict, float, bool, dict]:
        r = self._ask({"action": action})
        return r["seen"], r["reward"], r["done"], r["info"]

    def _ask(self, message: dict) -> dict:
        return json.loads(self._world(message))

    def close(self) -> None:
        self._world.close()

    def __enter__(self):
        return self

    def __exit__(self, *_) -> None:
        self.close()


# ---------- a Python function as a program: python -m dryrun.host file.py:function ----------
def _load(where: str):
    module, name = where.rsplit(":", 1)
    if module.endswith(".py"):
        path = Path(module).resolve()
        sys.path.insert(0, str(path.parent))
        spec = importlib.util.spec_from_file_location(path.stem, path)
        loaded = importlib.util.module_from_spec(spec)
        sys.modules[path.stem] = loaded
        spec.loader.exec_module(loaded)
    else:
        sys.path.insert(0, os.getcwd())
        loaded = importlib.import_module(module)
    found = getattr(loaded, name)
    return found() if isinstance(found, type) else found


def main() -> None:
    out, sys.stdout = sys.stdout, sys.stderr  # what the agent prints does not mix with its answers
    act = _load(sys.argv[1])
    for row in sys.stdin:
        out.write(json.dumps(act(json.loads(row))) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
