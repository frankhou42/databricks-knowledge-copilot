"""Answers like Ollama, with fixed replies, so that the browser tests need no model."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def reply(question: str, passages: str) -> dict:
    if "uart_poll_in" in question:
        return {
            "found": True,
            "source": 1,
            "quote": "returns a character or -1 when no valid data is available",
            "answer": "It returns -1 when there is no data.",
        }  # noqa: E501
    if "invented" in question:
        return {
            "found": True,
            "source": 1,
            "quote": "The moon is made of green cheese.",
            "answer": "Cheese.",
        }
    if question == "fine":
        return {"wanted": "", "given": "", "answers": True}
    return {"source": 0, "quote": "", "answer": ""}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/embed":
            words = ("uart", "poll", "data", "can", "sensor", "queue")
            out = {"embeddings": [[t.lower().count(w) + 0.01 for w in words] for t in body["input"]]}
        else:
            text = body["messages"][1]["content"]
            if "answers" in body["format"]["properties"]:  # the second look
                text = "Question: fine"
            question = re.search(r"Question: (.*)", text)[1]
            if "break" in question:
                self.send_error(500)
                return
            out = {"message": {"content": json.dumps(reply(question, text))},
                   "prompt_eval_count": 1000, "eval_count": 50}  # fmt: skip
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", 11499), Handler).serve_forever()
