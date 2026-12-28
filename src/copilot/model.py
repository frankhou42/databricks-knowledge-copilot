"""Calls of local models through Ollama."""

import json
import os
from dataclasses import dataclass, field

import httpx
import numpy as np


class ModelError(Exception):
    pass


@dataclass
class Ollama:
    name: str = os.environ.get("COPILOT_MODEL", "gemma3:4b")
    embedder: str = os.environ.get("COPILOT_EMBEDDER", "nomic-embed-text")
    url: str = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    timeout: float = float(os.environ.get("COPILOT_TIMEOUT", "60"))
    calls: list[dict] = field(default_factory=list)

    def _post(self, path: str, body: dict) -> dict:
        try:
            r = httpx.post(self.url + path, json=body, timeout=self.timeout)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise ModelError(f"the model didn't answer ({type(e).__name__})") from e

    def ask(self, system: str, user: str, schema: dict, limit: int = 400) -> dict:
        r = self._post("/api/chat", {
            "model": self.name, "stream": False, "format": schema,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"temperature": 0, "seed": 1, "num_ctx": 8192, "num_predict": limit},
        })  # fmt: skip
        try:
            text = r["message"]["content"]
            self.calls.append({"output": text, "tokens_in": r.get("prompt_eval_count", 0),
                               "tokens_out": r.get("eval_count", 0)})  # fmt: skip
            out = json.loads(text)
        except (KeyError, TypeError, ValueError) as e:
            raise ModelError("the model's answer can't be read") from e
        if not isinstance(out, dict):
            raise ModelError("the model's answer can't be read")
        return out

    def embed(self, texts: list[str], kind: str) -> np.ndarray:
        """`kind` is "query" or "document"; this model was trained with these prefixes."""
        out = []
        for i in range(0, len(texts), 32):
            batch = [f"search_{kind}: {t[:6000]}" for t in texts[i : i + 32]]
            r = self._post("/api/embed", {"model": self.embedder, "input": batch, "truncate": True})
            out += r.get("embeddings") or []
        if len(out) != len(texts):
            raise ModelError("the embedding model gave too few vectors")
        v = np.array(out, dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)
