"""The HTTP service behind the chat page.

uvicorn copilot.api:create_app --factory
"""

import hashlib
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import answer
from .index import Index, read
from .model import ModelError, Ollama
from .store import Store

log = logging.getLogger("uvicorn.error")
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self';"
    " base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
HOW = "hybrid"
RELEASE = os.environ.get("COPILOT_RELEASE", "dev")


class Question(BaseModel):
    question: Annotated[str, Field(min_length=3, max_length=500, pattern=r"\S")]


class Vote(BaseModel):
    vote: Literal[-1, 1]
    note: Annotated[str, Field(max_length=500)] = ""


def vectors(passages, model, folder: Path) -> np.ndarray:
    """Embeds the corpus once. The file name depends on the text, so it can't get stale."""
    text = "\0".join(f"{p.id}\0{p.title}\0{p.text}" for p in passages) + model.embedder
    file = folder / f"vectors-{hashlib.sha256(text.encode()).hexdigest()[:16]}.npy"
    if file.exists():
        return np.load(file)
    v = model.embed([f"{p.title}\n{p.text}" for p in passages], "document")
    folder.mkdir(parents=True, exist_ok=True)
    np.save(file, v)
    return v


def create_app(corpus: Path | None = None, data: Path | None = None, make_model=Ollama) -> FastAPI:
    corpus = corpus or Path(os.environ.get("COPILOT_CORPUS", "corpus"))
    data = data or Path(os.environ.get("COPILOT_DATA", "out"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        passages, app.state.broken = read(corpus)
        for b in app.state.broken:
            log.warning("%s %s", b["page"], b["problem"])
        try:
            v, app.state.how = vectors(passages, make_model(), data), HOW
        except ModelError as e:
            # The word search works without the embedding model. Better than nothing.
            log.warning("only the word search is available: %s", e)
            v, app.state.how = None, "bm25"
        app.state.index = Index(passages, v)
        data.mkdir(parents=True, exist_ok=True)
        app.state.store = Store(data / "questions.db")
        yield

    app = FastAPI(title="Engineering knowledge copilot", lifespan=lifespan)

    @app.post("/api/ask")
    def ask(body: Question):
        model, index = make_model(), app.state.index
        r = answer.ask(index, model, body.question.strip(), app.state.how)
        tokens = sum(c["tokens_in"] + c["tokens_out"] for c in getattr(model, "calls", []))
        id = app.state.store.add(RELEASE, body.question.strip(), r, tokens)
        shown = [index.by_id[i] for i in r.passages]
        return {"id": id, **r.as_dict(),
                "passages": [{"id": p.id, "page": p.page, "title": p.title, "text": p.text}
                             for p in shown]}  # fmt: skip

    @app.post("/api/questions/{id}/vote")
    def vote(id: int, body: Vote):
        if not app.state.store.vote(id, body.vote, body.note.strip()):
            raise HTTPException(404, "There is no such question.")
        return {"ok": True}

    @app.get("/api/insights")
    def insights():
        return {**app.state.store.insights(), "broken": app.state.broken,
                "passages": len(app.state.index.passages), "search": app.state.how}  # fmt: skip

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    web = Path(os.environ.get("WEB_DIR", "web/dist"))
    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app
