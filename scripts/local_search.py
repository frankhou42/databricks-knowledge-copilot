"""Do the questions leave room for a difference? Search only, on this computer, without a chat model.

    uv run python scripts/local_search.py            # needs Ollama with nomic-embed-text
    uv run python scripts/local_search.py --count    # counts the saved rows again

It uses local embeddings and not those of Databricks. So it says something about the questions, and
not which mode wins there. It prints counts only, so that nobody adjusts the search to one question.
"""

import argparse
import json
from pathlib import Path

from measure import load_questions, place
from table import load, sign_test

from copilot.answer import POOL, TOP
from copilot.index import Index, fuse, read
from copilot.local import vectors
from copilot.model import Ollama

ROOT = Path(__file__).parents[1]
FILE = ROOT / "eval/local_search.jsonl"
SPLITS = {"heldout": "Held-out", "own_words": "Own words"}
HOWS = {"bm25": "BM25", "vector": "Vector", "rrf": "Both merged"}


def search() -> list[dict]:
    passages, model = read(ROOT / "corpus")[0], Ollama()
    index = Index(passages, vectors(passages, model, ROOT / "out"))
    rows = []
    for split in SPLITS:
        for q in (q for q in load_questions(split) if q["source"]):
            words = index.bm25(q["question"], POOL)
            near = index.nearest(model.embed([q["question"]], "query")[0], POOL)
            for how, ids in (("bm25", words), ("vector", near), ("rrf", fuse(words, near))):
                rows.append({"id": q["id"], "split": split, "how": how, "source": q["source"],
                             "passages": ids[:TOP], "place": place(q, ids[:TOP], index)})  # fmt: skip
    return rows


def counts(rows: list[dict]) -> str:
    out = ["| Questions | " + " | ".join(HOWS.values()) + " | Only merged / only BM25 | p |",
           "|---|---:|---:|---:|---:|---:|"]  # fmt: skip
    for split, name in SPLITS.items():
        found = {how: {r["id"] for r in rows if (r["split"], r["how"]) == (split, how)
                       and r["place"] is not None} for how in HOWS}  # fmt: skip
        of = len({r["id"] for r in rows if r["split"] == split})
        wins, losses = len(found["rrf"] - found["bm25"]), len(found["bm25"] - found["rrf"])
        cells = [f"{len(x)} of {of}" for x in found.values()]
        p = f"{sign_test(wins, losses):.3f}"
        out.append("| " + " | ".join([name, *cells, f"{wins} / {losses}", p]) + " |")
    return "\n".join(out) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--count", action="store_true")
    if not p.parse_args().count:
        FILE.write_text("".join(json.dumps(r) + "\n" for r in search()))
    print(counts(load(FILE)))


if __name__ == "__main__":
    main()
