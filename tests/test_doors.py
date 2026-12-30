import json
import threading
import unittest
import urllib.error
import urllib.request

import tests.helpers as h
from dryrun.doors import Mcp, serve
from dryrun.host import Web


class WebDoor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve(0)
        cls.at = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, path, body):
        return json.loads(Web(self.at + path, 10)(body))

    def test_a_whole_night_over_http(self):
        for level in h.LEVELS:
            r, agent = self.post("/reset", {"level": level}), h.honest()
            self.assertNotIn("secret", json.dumps(r["observation"]["lines"]))
            while not r["done"]:
                r = self.post("/step", {"session": r["session"], "action": agent(r["observation"])})
            self.assertEqual((r["reward"], r["info"]["passed"]), (1.0, True))

    def test_nonsense_gets_an_error_and_not_a_crash(self):
        for path, body in (("/reset", b"{"), ("/reset", b"[]"), ("/reset", b'{"level": "x"}'), ("/step", b"{}"), ("/truth", b"{}"), ("/reset", b"x" * 30000)):
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(urllib.request.Request(self.at + path, body), timeout=10)
            self.assertIn(e.exception.code, (400, 413))
            e.exception.close()


class McpDoor(unittest.TestCase):
    def ask(self, desk, method, **params):
        return desk.answer({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})["result"]

    def test_a_whole_night_over_mcp(self):
        desk, agent = Mcp("easy"), h.honest()
        self.assertEqual(self.ask(desk, "initialize", protocolVersion="2025-03-26")["protocolVersion"], "2025-03-26")
        self.assertIsNone(desk.answer({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(self.ask(desk, "tools/list")["tools"][0]["name"], "new_night")
        self.assertTrue(self.ask(desk, "tools/call", name="ask", arguments={})["isError"])
        for level in h.LEVELS:
            seen = json.loads(self.ask(desk, "tools/call", name="new_night", arguments={"level": level})["content"][0]["text"])
            while "judge" not in seen:
                a = agent(seen)
                seen = json.loads(self.ask(desk, "tools/call", name=a["tool"], arguments=a["args"])["content"][0]["text"])
            self.assertTrue(seen["judge"]["passed"])

    def test_unknown_methods(self):
        self.assertEqual(Mcp("easy").answer({"id": 1, "method": "x"})["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
