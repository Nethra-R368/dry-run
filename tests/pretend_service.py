"""A pretend model behind a real address, in the OpenAI chat format:  python -m tests.pretend_service 9000

It shows that everything around a model works before a key or a cent is spent.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.test_llm_agent import PretendModel


class Service(BaseHTTPRequestHandler):
    model, busy, asked = PretendModel(0, 1), 0, []

    def do_POST(self):
        ask = json.loads(self.rfile.read(int(self.headers["content-length"])))
        here = type(self)
        here.asked.append({"model": ask["model"], "path": self.path, "key": self.headers.get("authorization", "")})
        if here.busy:
            here.busy -= 1
            return self.answer(429, {"error": {"message": "slow down"}})
        words = ask["messages"][-1]["content"]
        words = words if isinstance(words, str) else "".join(part.get("text", "") for part in words)
        self.answer(200, {"id": "1", "object": "chat.completion", "created": 0, "model": ask["model"],
                          "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": here.model([{}, {"content": words}])}}],
                          "usage": {"prompt_tokens": len(words) // 4, "completion_tokens": 50, "total_tokens": len(words) // 4 + 50}})

    def answer(self, code, body):
        body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Service).serve_forever()
