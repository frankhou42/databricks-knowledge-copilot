"""From a question to an answer whose citations were checked, or to "I don't know"."""

import re
import time
from dataclasses import asdict, dataclass, field

import mlflow
from mlflow.entities import SpanType

from . import config
from .index import Index, Passage, fuse
from .model import ModelError
from .search import Search, SearchError

TOP = 5  # passages that the model reads
POOL = 20  # candidates from each search
MODES = ["bm25", "vector", "rrf", "native"]  # on Databricks
TEXT = {"type": "string", "maxLength": 600}
SHORT = {"type": "string", "maxLength": 150}

# The fields come in this order on purpose. A small model that first has to say whether it found
# an answer says no before it has looked.
ANSWER = {
    "type": "object",
    "properties": {"source": {"type": "integer"}, "quote": TEXT, "answer": TEXT},
    "required": ["source", "quote", "answer"],
}
ANSWER_SYSTEM = """You answer questions of engineers from numbered passages.

First find the sentence that answers the question, then answer from that sentence alone.
- source: the number of the passage that holds the sentence
- quote: the sentence or line, copied exactly from the passage
- answer: a direct answer to the question in one sentence, with the exact names and numbers of
  the quote. Don't mention passage or source numbers in the answer.

If no passage answers the question: source is 0, quote and answer are empty. Never answer from
your own knowledge. Answer with JSON."""

CHECK = {
    "type": "object",
    "properties": {"wanted": SHORT, "given": SHORT, "answers": {"type": "boolean"}},
    "required": ["wanted", "given", "answers"],
}
# Databricks enforces no maxLength, and the model may copy a whole passage into "given".
CHECK_LIMIT = 800
CHECK_SYSTEM = """You check answers strictly. You get a question, a passage from a document, and an
answer that somebody wrote from it.
- wanted: what a complete answer must contain, in a few words. Name the kind of thing, such as a
  number of volts, a function name, a yes or no, a reason, and every condition in the question
- given: the words of the passage that are exactly that, or "nothing"
- answers: true only if the passage gives what is wanted and the answer says the same. False if the
  passage is about the same topic but gives something else, or leaves out a condition.
Examples of false: the question asks how many, and no number is given; the question asks about one
language, product or version, and the passage doesn't name it.
Answer with JSON."""

RANK = {
    "type": "object",
    "properties": {"best": {"type": "array", "items": {"type": "integer"}, "maxItems": TOP}},
    "required": ["best"],
}
RANK_SYSTEM = """You get a question and numbered passages. List the numbers of the passages that
help most to answer it, the best first, at most five. Answer with JSON."""

DONT_KNOW = "I don't know. The documents that I found don't say this."


@dataclass
class Result:
    outcome: str  # answered, unknown or failed
    answer: str
    passages: list[str]  # IDs of what was retrieved, the best first
    cited: str | None = None
    quote: str | None = None
    reason: str = ""  # why there is no answer
    seconds: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def ranked(index: Index, search: Search, question: str, how: str) -> list[str]:
    if how == "bm25":
        return index.bm25(question, TOP)
    if how == "vector":
        return search.ids(question, TOP)
    if how == "rrf":
        return fuse(index.bm25(question, POOL), search.ids(question, POOL))[:TOP]
    if how == "native":
        return search.ids(question, POOL, "hybrid")[:TOP]
    raise ValueError(how)


def passages(index: Index, search: Search, question: str, how: str) -> list[dict]:
    """The best passages, in the shape that MLflow's groundedness judge reads from the trace."""
    with mlflow.start_span("retrieve", span_type=SpanType.RETRIEVER) as span:
        span.set_inputs({"question": question, "how": how})
        ids = ranked(index, search, question, how)
        if strange := [i for i in ids if i not in index.by_id]:
            raise SearchError(f"the search index is out of date: it has {strange[0]}")
        found = [{"id": i, "page_content": index.by_id[i].text,
                  "metadata": {"doc_uri": index.by_id[i].page}} for i in ids]  # fmt: skip
        span.set_outputs(found)
        return found


def retrieve(index: Index, model, question: str, how: str, search: Search | None = None) -> list[str]:
    """`how` is one of MODES, or "hybrid" or "rerank" for the local version with Ollama."""
    if how in MODES:
        return [p["id"] for p in passages(index, search, question, how)]
    words = index.bm25(question, POOL)
    near = index.nearest(model.embed([question], "query")[0], POOL)
    both = fuse(words, near)
    if how == "hybrid":
        return both[:TOP]
    pool = both[:12]
    listed = "\n\n".join(f"[{n}] {clip(index.by_id[i], 90)}" for n, i in enumerate(pool, 1))
    best = model.ask(RANK_SYSTEM, f"Question: {question}\n\n{listed}", RANK, 60).get("best")
    chosen = [pool[n - 1] for n in best if type(n) is int and 0 < n <= len(pool)] if (
        isinstance(best, list)) else []  # fmt: skip
    return list(dict.fromkeys([*chosen, *pool]))[:TOP]


def clip(p: Passage, words: int) -> str:
    return f"{p.title}\n" + " ".join(p.text.split()[:words])


def flat(text: str) -> str:
    text = re.sub(r"[“”\"'`’*]", "", text)
    return " ".join(text.split()).strip(" .…").casefold()


def holds(p: Passage, quote: str) -> bool:
    """Is the quote in the passage? Sentences may be left out between two quoted ones."""
    text = flat(p.text)
    parts = [flat(x) for x in re.split(r"(?<=[.!?])\s+|\n+|…|\.\.\.", quote)]
    return flat(quote) in text or all(x in text for x in parts)


def ask(index: Index, model, question: str, how: str = "hybrid",
        search: Search | None = None) -> Result:  # fmt: skip
    with mlflow.start_span("ask", span_type=SpanType.CHAIN) as span:
        span.set_inputs({"question": question})
        name = getattr(model, "name", type(model).__name__)
        span.set_attributes({"how": how, "model": name, "commit": config.COMMIT})
        r = answer(index, model, question, how, search)
        span.set_outputs(r.as_dict())
        return r


def answer(index: Index, model, question: str, how: str, search: Search | None) -> Result:
    start = time.monotonic()
    found: list[str] = []
    seconds: dict = {}
    try:
        if strange := index.never_mentioned(question):
            told = f"I don't know. The documents never mention “{strange[0]}”."
            return Result("unknown", told, [], reason="a name in the question is in no document",
                          seconds={"search": 0.0, "total": 0.0})  # fmt: skip
        found = retrieve(index, model, question, how, search)
        seconds["search"] = round(time.monotonic() - start, 3)
        if not found:
            r = Result("unknown", DONT_KNOW, [], reason="the search found nothing")
        else:
            r = read(index, model, question, found)
    except ModelError as e:
        what = "search" if isinstance(e, SearchError) else "model"
        r = Result("failed", f"The {what} isn't available right now. Please try again.", found,
                   reason=str(e))  # fmt: skip
    seconds["total"] = round(time.monotonic() - start, 3)
    r.seconds = seconds
    return r


def read(index: Index, model, question: str, found: list[str]) -> Result:
    shown = [index.by_id[i] for i in found]
    listed = "\n\n".join(f"[{n}] {p.title}\n{p.text}" for n, p in enumerate(shown, 1))
    out = model.ask(ANSWER_SYSTEM, f"{listed}\n\nQuestion: {question}", ANSWER)
    answer, quote, source = out.get("answer"), out.get("quote"), out.get("source")

    def unknown(reason):
        return Result("unknown", DONT_KNOW, found, reason=reason)

    if source == 0 or answer == "":
        return unknown("the model found no answer in the passages")
    if not isinstance(answer, str) or not answer.strip():
        return unknown("the model gave no answer")
    if type(source) is not int or not 0 < source <= len(shown):
        return unknown("the model cited a passage that wasn't retrieved")
    if not isinstance(quote, str) or len(flat(quote)) < 8:
        return unknown("the model gave no quote")
    cited = next((p for p in [shown[source - 1], *shown] if holds(p, quote)), None)
    if cited is None:
        return unknown("the quote is not in the passages")
    verdict = model.ask(CHECK_SYSTEM, f"Question: {question}\n\nPassage: {cited.title}\n"
                        f"{cited.text}\n\nAnswer: {answer}", CHECK, CHECK_LIMIT)  # fmt: skip
    if verdict.get("answers") is not True:
        return unknown("the check found that the passage doesn't answer the question")
    return Result("answered", answer.strip(), found, cited.id, quote.strip())
