"""From a question to an answer whose citations were checked, or to "I don't know"."""

import re
import time
from dataclasses import asdict, dataclass, field

from .index import Index, Passage, fuse
from .model import ModelError

TOP = 5  # passages that the model reads
POOL = 20  # candidates from each search
TEXT = {"type": "string"}

ANSWER = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "source": {"type": "integer"},
        "quote": TEXT,
        "answer": TEXT,
    },
    "required": ["found", "source", "quote", "answer"],
}
ANSWER_SYSTEM = """You answer questions of engineers. Use only the numbered passages.

- found: true only if a passage states the answer. A passage about the same topic isn't enough.
- source: the number of the passage that states it, or 0.
- quote: the sentence or line in that passage that states it, copied exactly. Empty if not found.
- answer: the answer in one or two sentences, from the quote. Empty if not found.

If the passages don't state the answer, found is false. Never answer from your own knowledge.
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


def retrieve(index: Index, model, question: str, how: str) -> list[str]:
    """`how` is "bm25", "hybrid" or "rerank"."""
    words = index.bm25(question, TOP if how == "bm25" else POOL)
    if how == "bm25":
        return words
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


def ask(index: Index, model, question: str, how: str = "hybrid") -> Result:
    start = time.monotonic()
    found: list[str] = []
    seconds: dict = {}
    try:
        found = retrieve(index, model, question, how)
        seconds["search"] = round(time.monotonic() - start, 3)
        if not found:
            r = Result("unknown", DONT_KNOW, [], reason="the search found nothing")
        else:
            r = read(index, model, question, found)
    except ModelError as e:
        r = Result("failed", "The model isn't available right now. Please try again.", found,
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

    if out.get("found") is not True:
        return unknown("the model found no answer in the passages")
    if not isinstance(answer, str) or not answer.strip():
        return unknown("the model gave no answer")
    if type(source) is not int or not 0 < source <= len(shown):
        return unknown("the model cited a passage that wasn't retrieved")
    if not isinstance(quote, str) or len(flat(quote)) < 8:
        return unknown("the model gave no quote")
    cited = next((p for p in [shown[source - 1], *shown] if flat(quote) in flat(p.text)), None)
    if cited is None:
        return unknown("the quote is not in the passages")
    return Result("answered", answer.strip(), found, cited.id, quote.strip())
