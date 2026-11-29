"""
Scripted stand-in for a local Ollama server, used only by the desktop end-to-end tests.

It speaks the two endpoints Covemind uses: GET /api/tags (installed models) and the
OpenAI-compatible POST /v1/chat/completions. Replies are chosen by markers in the user's
message so tests are deterministic and need no API key or internet:

  E2E-ASK   -> asks to open an unknown program (needs the owner's permission), then reports
               what the tool returned ("Result: ...")
  anything  -> "Hello from the mock AI."

Usage: python mock_llm.py <port>
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "mock-chat"


def _reply(messages: list) -> dict:
    text = " ".join(str(m.get("content") or "") for m in messages if m.get("role") == "user")
    tool_results = [m for m in messages if m.get("role") == "tool"]
    if "E2E-ASK" in text:
        if tool_results:
            return {"role": "assistant", "content": "Result: " + str(tool_results[-1].get("content"))[:300]}
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [{
                "id": "call_e2e_1",
                "type": "function",
                # A path that doesn't exist: needs permission (not a known app) and, once
                # allowed, fails cleanly with "Failed to open" instead of launching anything.
                "function": {"name": "open_application",
                             "arguments": json.dumps({"app_name": r"C:\covemind-e2e\missing-app.exe"})},
            }],
        }
    return {"role": "assistant", "content": "Hello from the mock AI."}


class Handler(BaseHTTPRequestHandler):
    def _send(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/api/tags"):
            self._send({"models": [{"name": MODEL}]})
        else:
            self._send({"status": "ok"})

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(length) or b"{}")
        message = _reply(data.get("messages") or [])
        self._send({
            "id": "chatcmpl-e2e",
            "object": "chat.completion",
            "model": MODEL,
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "tool_calls" if message.get("tool_calls") else "stop"}],
        })

    def log_message(self, *_args):  # keep test output quiet
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 11999
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
