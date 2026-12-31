"""The original, local evaluation with Ollama. Its grading and its table are used on Databricks too.

Asks every evaluation question and sorts what goes wrong.

    uv run python scripts/evaluate.py --out out/local              # held out: BM25 and hybrid
    uv run python scripts/evaluate.py --split dev --how bm25 hybrid rerank --out out/dev

A failure is one of three kinds:
- wrong: an answer without the key fact
- unsupported: an answer to a question that the documents don't answer, or an answer whose
  cited passage isn't one that states it
- missing: "I don't know" although the documents have the answer
"""

import argparse
import json
import platform
import re
import statistics
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from copilot import answer
from copilot.api import vectors
from copilot.index import Index, read
from copilot.model import Ollama

ROOT = Path(__file__).parents[1]
NAMES = {"bm25": "BM25", "hybrid": "Hybrid", "rerank": "Hybrid and model reranking"}


def flat(text: str) -> str:
    return re.sub(r"[*\s]+", " ", text)


def grade(q: dict, r, index: Index) -> dict:
    def states(id):
        p = index.by_id[id]
        return p.page == q["source"] and flat(q["passage"]) in flat(p.text)

    found = q["source"] is not None and any(states(i) for i in r.passages)
    if r.outcome == "failed":
        kind = "failed"
    elif q["source"] is None:
        kind = "right refusal" if r.outcome == "unknown" else "unsupported"
    elif r.outcome == "unknown":
        kind = "missing"
    elif not re.search(q["key"], r.answer, re.I | re.S):
        kind = "wrong"
    elif index.by_id[r.cited].page != q["source"]:
        kind = "unsupported"
    else:
        kind = "right answer"
    return {"kind": kind, "found": found}


def table(rows: list[dict], hows: list[str], names: dict = NAMES) -> str:
    out = ["| | " + " | ".join(names[h] for h in hows) + " |", "|---|" + "---:|" * len(hows)]

    def line(name, f):
        out.append(f"| {name} | " + " | ".join(f([r for r in rows if r["how"] == h])
                                                for h in hows) + " |")  # fmt: skip

    def share(some, of):
        percent = f" ({len(some) / len(of):.0%})" if of else ""
        return f"{len(some)} of {len(of)}{percent}"

    def kinds(r, *k):
        return [x for x in r if x["kind"] in k]

    def has(r):
        return [x for x in r if x["source"]]

    def hasnt(r):
        return [x for x in r if not x["source"]]

    line("Right passage in the top 5", lambda r: share([x for x in r if x["found"]], has(r)))
    line("Right answer with the right source", lambda r: share(kinds(r, "right answer"), has(r)))
    line("Answers that are right and supported",
         lambda r: share(kinds(r, "right answer"), [x for x in r if x["outcome"] == "answered"]))  # fmt: skip
    line("Refused when there is no answer", lambda r: share(kinds(r, "right refusal"), hasnt(r)))
    line("Failure: wrong", lambda r: str(len(kinds(r, "wrong"))))
    line("Failure: unsupported", lambda r: str(len(kinds(r, "unsupported"))))
    line("Failure: missing", lambda r: str(len(kinds(r, "missing"))))
    line("Failure: no model answer", lambda r: str(len(kinds(r, "failed"))))

    def middle(r, key):
        return statistics.median(x["seconds"][key] for x in r)

    line("Search time, median", lambda r: f"{middle(r, 'search') * 1000:.0f} ms")
    line("Whole answer, median", lambda r: f"{middle(r, 'total'):.1f} s")
    line("Tokens per question", lambda r: f"{sum(x['tokens'] for x in r) / len(r):,.0f}")
    return "\n".join(out) + "\n"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["dev", "heldout"], default="heldout")
    p.add_argument("--how", nargs="+", choices=list(NAMES), default=["bm25", "hybrid"])
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.split == "dev" and a.out.resolve() == ROOT / "results":
        sys.exit("results/ is for the held-out questions")
    questions = [json.loads(x) for x in (ROOT / "eval/questions.jsonl").read_text().splitlines()]
    questions = [q for q in questions if q["split"] == a.split]
    passages, broken = read(ROOT / "corpus")
    model = Ollama(timeout=300)
    index = Index(passages, vectors(passages, model, ROOT / "out"))
    model.ask("Answer with JSON.", "Say hello.", {"type": "object"}, 20)  # load it first
    tags = {t["name"]: t["digest"] for t in httpx.get(f"{model.url}/api/tags").json()["models"]}
    manifest = {
        "started": datetime.now(UTC).isoformat(timespec="seconds"), "split": a.split,
        "questions": len(questions), "passages": len(passages), "broken": broken,
        "commit": git("rev-parse", "HEAD"),
        "uncommitted_changes": bool(git("status", "--porcelain", "--", "src", "scripts", "corpus",
                                        "eval")),
        "command": "python " + " ".join(sys.argv),
        "models": {n: tags.get(n) or tags.get(f"{n}:latest") for n in (model.name, model.embedder)},
        "ollama": httpx.get(f"{model.url}/api/version").json()["version"],
        "machine": f"{platform.system()} {platform.machine()}", "python": platform.python_version(),
    }  # fmt: skip
    a.out.mkdir(parents=True, exist_ok=True)
    rows = []
    with (a.out / "raw.jsonl").open("w") as raw:
        for i, q in enumerate(questions):
            # Another order each time, so that no system always runs first.
            for how in a.how[i % len(a.how) :] + a.how[: i % len(a.how)]:
                model.calls = []
                r = answer.ask(index, model, q["question"], how)
                row = {**q, "how": how, **r.as_dict(), **grade(q, r, index),
                       "tokens": sum(c["tokens_in"] + c["tokens_out"] for c in model.calls),
                       "model_output": [c["output"] for c in model.calls]}  # fmt: skip
                rows.append(row)
                raw.write(json.dumps(row) + "\n")
                raw.flush()
                if not row["kind"].startswith("right"):
                    print(q["id"], how, row["kind"], "found" if row["found"] else "-", "|",
                          q["question"], "|", r.answer[:120], "|", r.reason, flush=True)  # fmt: skip
    manifest["finished"] = datetime.now(UTC).isoformat(timespec="seconds")
    (a.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    text = table(rows, a.how)
    (a.out / "table.md").write_text(text)
    print(f"\n{text}")


if __name__ == "__main__":
    main()
