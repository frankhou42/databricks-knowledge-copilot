"""Cuts the corpus into passages and searches them by words, by meaning, or both."""

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np

WORDS = 170  # a passage is about this long
# Words that nearly every question has. They would only add noise to a word search.
COMMON = set("a an and are as at be by can do does for from get give has have how i if in is it its"
             " me my no not of on one or should that the their there this to use used using was"
             " what when where which who why will with would you your".split())  # fmt: skip


@dataclass(frozen=True)
class Passage:
    id: str  # page and number, such as docs/kernel/services/polling.md#3
    page: str
    title: str  # the headings above it
    text: str


def read(folder: Path) -> tuple[list[Passage], list[dict]]:
    """All passages, and the files that couldn't be used with the reason."""
    passages, broken = [], []
    for f in sorted(folder.rglob("*.md")):
        page = f.relative_to(folder).as_posix()
        if page == "SOURCE.md":
            continue
        try:
            found = split(page, f.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, OSError) as e:
            broken.append({"page": page, "problem": f"can't be read ({type(e).__name__})"})
            continue
        if not found:
            broken.append({"page": page, "problem": "holds no text"})
        passages += found
    return passages, broken


def split(page: str, text: str) -> list[Passage]:
    out: list[Passage] = []
    path: list[str] = []
    code = False
    block: list[str] = []

    def close():
        paragraphs = [p.strip("\n") for p in re.split(r"\n\s*\n", "\n".join(block)) if p.strip()]
        block.clear()
        part: list[str] = []
        for p in [*paragraphs, None]:
            if part and (p is None or len(" ".join([*part, p]).split()) > WORDS):
                body = "\n\n".join(part)
                if re.search(r"\w{3}", body):
                    out.append(Passage(f"{page}#{len(out) + 1}", page, " > ".join(path), body))
                part = []
            if p is not None:
                # One paragraph can be longer than a passage, such as a log in an issue.
                words = p.split(" ")
                while len(words) > 2 * WORDS:
                    part.append(" ".join(words[:WORDS]))
                    out.append(Passage(f"{page}#{len(out) + 1}", page, " > ".join(path),
                                       "\n\n".join(part)))  # fmt: skip
                    part, words = [], words[WORDS:]
                part.append(" ".join(words))

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            code = not code
        if not code and (m := re.match(r"^(#+) (.+)$", line)):
            close()
            path = [*path[: len(m[1]) - 1], m[2].strip()]
        else:
            block.append(line)
    close()
    return out


class Index:
    """`embed` turns a list of texts into one vector each; None means words only."""

    def __init__(self, passages: list[Passage], vectors: np.ndarray | None = None):
        self.passages = passages
        self.by_id = {p.id: p for p in passages}
        self.vectors = vectors
        self.words = {w for p in passages for w in re.findall(r"\w+", f"{p.title} {p.text}".lower())}
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE VIRTUAL TABLE p USING fts5(id UNINDEXED, title, text,"
                        " tokenize = \"porter unicode61 tokenchars '_'\")")  # fmt: skip
        self.db.executemany("INSERT INTO p VALUES (?, ?, ?)",
                            [(p.id, p.title, p.text) for p in passages])  # fmt: skip

    def never_mentioned(self, question: str) -> list[str]:
        """Names in the question (words with a capital letter, except the first word) that no
        document has. An answer about them can't come from here."""
        names = [w for w in re.findall(r"\w+", question)[1:] if len(w) > 1 and w != w.lower()]
        return [w for w in names if not {w.lower(), w.lower().rstrip("s")} & self.words]

    def bm25(self, question: str, n: int) -> list[str]:
        words = [w for w in re.findall(r"\w+", question.lower()) if w not in COMMON]
        if not words:
            return []
        query = " OR ".join(f'"{w}"' for w in dict.fromkeys(words))
        rows = self.db.execute("SELECT id FROM p WHERE p MATCH ? ORDER BY bm25(p), rowid LIMIT ?",
                               (query, n))  # fmt: skip
        return [r[0] for r in rows]

    def nearest(self, vector: np.ndarray, n: int) -> list[str]:
        order = np.argsort(-(self.vectors @ vector), kind="stable")[:n]
        return [self.passages[i].id for i in order]


def fuse(*rankings: list[str], k: int = 60) -> list[str]:
    """Reciprocal rank fusion: a passage that both searches like comes first."""
    score: dict[str, float] = {}
    for ranking in rankings:
        for place, id in enumerate(ranking):
            score[id] = score.get(id, 0) + 1 / (k + place)
    return sorted(score, key=lambda i: -score[i])
