"""Speaks enough of the Databricks REST API for the real client packages, with fixed answers."""

import base64
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))

from copilot.index import Index, read  # noqa: E402

ID, SECRET, TOKEN = "app-id", "app-secret", "short-lived"


def reply(question: str) -> dict:
    if "uart_poll_in" in question:
        return {"source": 1, "answer": "It returns -1 when there is no data.",
                "quote": "returns a character or -1 when no valid data is available"}  # fmt: skip
    if "pressure does the pump" in question:
        return {"source": 1, "quote": "The pump starts at 40 bar.", "answer": "At 40 bar."}
    if "invented" in question:
        return {"source": 1, "quote": "The moon is made of green cheese.", "answer": "Cheese."}
    return {"source": 0, "quote": "", "answer": ""}


class Handler(BaseHTTPRequestHandler):
    def answer(self, body: dict, status: int = 200):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def gone(self):
        self.answer({"error_code": "RESOURCE_DOES_NOT_EXIST", "message": self.path}, 404)

    def body(self) -> bytes:
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def refused(self, body) -> bool:
        self.server.seen.append((self.command, self.path, body))
        if self.headers.get("Authorization") == f"Bearer {TOKEN}":
            return False
        self.answer({"error_code": "UNAUTHENTICATED", "message": "no valid token"}, 401)
        return True

    def do_GET(self):
        host = f"http://{self.headers['Host']}"
        if self.path == "/.well-known/databricks-config":
            self.answer({"oidc_endpoint": host + "/oidc", "workspace_id": "1"})
            return
        if ".well-known" in self.path:
            self.answer({"authorization_endpoint": host + "/oidc/v1/authorize",
                         "token_endpoint": host + "/oidc/v1/token"})  # fmt: skip
            return
        raw = self.body()
        body = json.loads(raw) if raw else {}
        if self.refused(body):
            return
        s, url = self.server, urlsplit(self.path)
        given = {k: v[0] for k, v in parse_qs(url.query).items()}
        path = unquote(url.path)
        if m := re.fullmatch(r"/api/2.0/vector-search/endpoints/(\w+)", path):
            if m[1] in s.missing:
                self.gone()
                return
            self.answer({"name": m[1], "endpoint_status": {"state": "ONLINE"}})
        elif m := re.fullmatch(r"/api/2.0/vector-search/(?:endpoints/copilot/)?indexes/([\w.]+)", path):
            if m[1] in s.missing:
                self.gone()
                return
            self.answer({
                "name": m[1], "endpoint_name": "copilot", "primary_key": "id", "index_type": "DELTA_SYNC",
                "delta_sync_index_spec": {"embedding_source_columns": [
                    {"name": "search_text", "embedding_model_endpoint_name": "databricks-gte-large-en"}]},
                "status": {"ready": True, "detailed_state": "ONLINE_NO_PENDING_UPDATE",
                           "indexed_row_count": len(self.server.index.passages),
                           "index_url": f"{host}/api/2.0/vector-search/indexes/{m[1]}"},
            })  # fmt: skip
        elif self.path.endswith("/query"):
            ids = self.server.index.bm25(body["query_text"], body["num_results"])
            rows = {"data_array": [[i, 0.5] for i in ids]} if ids else {}
            self.answer({"manifest": {"columns": [{"name": "id"}, {"name": "score"}]},
                         "result": {"row_count": len(ids), **rows}})  # fmt: skip
        elif path == "/api/2.0/serving-endpoints":
            names = {"databricks-gemma-3-12b": "llm/v1/chat", "databricks-gte-large-en": "llm/v1/embeddings"}
            self.answer({"endpoints": [{"name": n, "task": t} for n, t in names.items()]})
        elif "/serving-endpoints/" in path:
            self.answer({"id": "1", "name": path.split("/")[-1]})
        elif path == "/api/2.0/repos":
            self.answer({"repos": [{"id": 1, "path": given["path_prefix"], "head_commit_id": "c" * 40}]})
        elif path == "/api/2.0/preview/scim/v2/Me":
            self.answer({"userName": "me@example.com"})
        elif path == "/api/2.0/mlflow/experiments/get-by-name":
            self.answer({"experiment": {"experiment_id": "77", "name": given["experiment_name"]}})
        elif path == "/api/2.2/jobs/runs/get":
            self.answer({"run_id": 5, "state": {"life_cycle_state": "TERMINATED", "result_state": s.job},
                         "tasks": [{"run_id": 6, "task_key": "run"}]})  # fmt: skip
        elif path == "/api/2.2/jobs/runs/get-output":
            good = {"notebook_output": {"result": json.dumps({"table": "THE TABLE", "rows": 3})}}
            self.answer(good if s.job == "SUCCESS" else {"error": "it broke", "error_trace": "line 7"})
        elif path.startswith("/api/2.0/fs/files/"):
            name = path.split("/")[-1]
            if name == "judge.jsonl":
                self.gone()
                return
            self.answer({"file": name})
        elif m := re.fullmatch(r"/api/2.0/apps/copilot(/deployments/d1)?", path):
            if "app" in s.missing:
                self.gone()
                return
            app = {"name": "copilot", "url": "https://app.example", "compute_status": {"state": "ACTIVE"}}
            self.answer({"deployment_id": "d1", "status": {"state": "SUCCEEDED"}} if m[1] else app)
        else:
            self.gone()

    def do_PATCH(self):
        if not self.refused(json.loads(self.body())):
            self.answer({"name": "copilot"})

    def do_POST(self):
        raw = self.body()
        if self.path == "/oidc/v1/token":
            given = base64.b64decode((self.headers.get("Authorization") or " ").split()[1]).decode()
            form = parse_qs(raw.decode())
            given = given if ":" in given else f"{form['client_id'][0]}:{form['client_secret'][0]}"
            if given != f"{ID}:{SECRET}":
                self.answer({"error": "invalid_client"}, 401)
                return
            self.answer({"access_token": TOKEN, "token_type": "Bearer", "expires_in": 3600})
            return
        body = json.loads(raw) if raw else {}
        if self.refused(body):
            return
        s, path = self.server, self.path.split("?")[0]
        if path in ("/api/2.0/vector-search/endpoints", "/api/2.0/vector-search/endpoints/copilot/indexes"):
            s.missing.discard(body["name"])
            self.answer({"name": body["name"]})
            return
        if path == "/api/2.0/apps":
            s.missing.discard("app")
        if path == "/api/2.2/jobs/runs/submit":
            self.answer({"run_id": 5})
            return
        if path.startswith("/api/2.0/"):  # sync an index; create, start or deploy an app
            self.answer({"name": "copilot", "deployment_id": "d1"})
            return
        if path.endswith("/embeddings"):
            one = {"object": "embedding", "index": 0, "embedding": [0.1] * 1024}
            use = {"prompt_tokens": 3, "total_tokens": 3}
            self.answer({"object": "list", "model": body["model"], "usage": use, "data": [one]})
            return
        text = body["messages"][1]["content"]
        question = re.search(r"Question: (.*)", text)[1]
        if "break" in question:
            self.answer({"error_code": "BAD_REQUEST", "message": "broken on purpose"}, 400)
            return
        if "maxLength" in raw.decode():
            self.answer({"error": "Invalid JSON schema - string types do not support maxLength"}, 400)
            return
        check = "answers" in body["response_format"]["json_schema"]["schema"]["properties"]
        out = {"wanted": "", "given": "", "answers": True} if check else reply(question)
        self.answer({
            "id": "1", "object": "chat.completion", "created": 0, "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(out)}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1050},
        })  # fmt: skip

    def log_message(self, *args):
        pass


def start() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.index, server.seen = Index(read(ROOT / "corpus")[0]), []
    server.missing, server.job = set(), "SUCCESS"  # what doesn't exist yet, and how jobs end
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
