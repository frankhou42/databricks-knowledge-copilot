"""Builds the results table again from the raw answers.

uv run python scripts/table.py            # writes results/table.md
uv run python scripts/table.py --check    # fails if results/table.md says something else
"""

import argparse
import json
import sys
from pathlib import Path

from evaluate import table

ROOT = Path(__file__).parents[1]
NAMES = {"bm25": "BM25", "vector": "Vector", "rrf": "BM25 and vector", "native": "AI Search hybrid"}


def load(file: Path) -> list[dict]:
    return [json.loads(x) for x in file.read_text().splitlines()] if file.exists() else []


def agreement(labels: list[dict], judged: list[dict]) -> str:
    """The judge says whether the five passages support the answer, the person whether the cited
    passage answers the question. So they can differ without one of them being wrong."""
    judge = {(j["id"], j["how"]): j["grounded"] for j in judged}
    both = [(x["answers"], judge[x["id"], x["how"]]) for x in labels if (x["id"], x["how"]) in judge]
    if not both:
        return ""
    same = sum(a == b for a, b in both)
    return (f"\nA person labelled {len(labels)} answers. The judge agrees on {same} of {len(both)}:"
            f" both yes {both.count((True, True))}, both no {both.count((False, False))},"
            f" only the person yes {both.count((True, False))},"
            f" only the judge yes {both.count((False, True))}.\n")  # fmt: skip


def build(folder: Path, labels: Path) -> str:
    rows = load(folder / "raw.jsonl")
    hows = [h for h in NAMES if any(r["how"] == h for r in rows)]
    return table(rows, hows, NAMES) + agreement(load(labels), load(folder / "judge.jsonl"))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--labels", type=Path, default=ROOT / "eval/hand_labels.jsonl")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = build(a.out, a.labels)
    file = a.out / "table.md"
    if a.check:
        sys.exit(None if file.read_text() == text else f"{file} doesn't match the raw answers")
    file.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
