"""The HTTP service behind the chat page.

uvicorn copilot.api:create_app --factory
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import mlflow
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from mlflow.entities import AssessmentSource
from pydantic import BaseModel, Field

from . import answer, config
from .index import Index, read
from .local import vectors  # noqa: F401  the original tests look for it here
from .model import ModelError, Ollama
from .search import connect
from .store import Store

log = logging.getLogger("uvicorn.error")
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self';"
    " base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
HOW = os.environ.get("COPILOT_HOW", "bm25")  # one of answer.MODES
RELEASE = os.environ.get("COPILOT_RELEASE", "dev")


class Question(BaseModel):
    question: Annotated[str, Field(min_length=3, max_length=500, pattern=r"\S")]


class Vote(BaseModel):
    vote: Literal[-1, 1]
    note: Annotated[str, Field(max_length=500)] = ""


def on_trace(trace: str | None, vote: Vote) -> bool:
    """Puts the vote on the question's trace too. The vote is already saved, so this may fail."""
    if not trace:
        return False
    try:
        mlflow.log_feedback(trace_id=trace, name="helpful", value=vote.vote == 1,
                            rationale=vote.note.strip() or None,
                            source=AssessmentSource("HUMAN", "app"))  # fmt: skip
        return True
    except Exception as e:
        log.warning("the vote isn't on the trace: %s", type(e).__name__)
        return False


def chat_model():
    if not config.in_databricks():
        return Ollama()
    from .databricks_model import DatabricksModel

    return DatabricksModel()


def create_app(corpus: Path | None = None, data: Path | None = None, make_model=chat_model,
               make_search=connect) -> FastAPI:  # fmt: skip
    corpus = corpus or Path(os.environ.get("COPILOT_CORPUS", "corpus"))
    data = data or Path(os.environ.get("COPILOT_DATA", "out"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        passages, app.state.broken = read(corpus)
        for b in app.state.broken:
            log.warning("%s %s", b["page"], b["problem"])
        app.state.index, app.state.search, app.state.how = Index(passages), None, "bm25"
        if HOW != "bm25":
            try:
                app.state.search, app.state.how = make_search(), HOW
            except ModelError as e:
                # The word search needs no workspace. Better than nothing.
                log.warning("only the word search is available: %s", e)
        if not os.environ.get("MLFLOW_TRACKING_URI"):
            mlflow.tracing.disable()  # without a server, the traces would fill this folder
        data.mkdir(parents=True, exist_ok=True)
        app.state.store = Store(data / "questions.db")
        yield

    app = FastAPI(title="Engineering knowledge copilot", lifespan=lifespan)

    @app.post("/api/ask")
    def ask(body: Question):
        model, index = make_model(), app.state.index
        r = answer.ask(index, model, body.question.strip(), app.state.how, app.state.search)
        if r.outcome == "failed" and not r.passages and app.state.how != "bm25":
            # Without passages, it was the search that failed. The word search needs no workspace.
            log.warning("asked again with the word search: %s", r.reason)
            r = answer.ask(index, model, body.question.strip(), "bm25")
        trace = mlflow.get_last_active_trace_id(thread_local=True)
        tokens = sum(c["tokens_in"] + c["tokens_out"] for c in getattr(model, "calls", []))
        id = app.state.store.add(RELEASE, body.question.strip(), r, tokens, trace)
        shown = [index.by_id[i] for i in r.passages]
        return {"id": id, **r.as_dict(),
                "passages": [{"id": p.id, "page": p.page, "title": p.title, "text": p.text}
                             for p in shown]}  # fmt: skip

    @app.post("/api/questions/{id}/vote")
    def vote(id: int, body: Vote):
        if not app.state.store.vote(id, body.vote, body.note.strip()):
            raise HTTPException(404, "There is no such question.")
        return {"ok": True, "on_trace": on_trace(app.state.store.trace(id), body)}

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
