"""Builds the results again from the raw answers: table.md, and differences.md with every question
on which the modes differ.

    uv run python scripts/table.py                              # the held-out questions
    uv run python scripts/table.py --out results/own_words
    uv run python scripts/table.py --check                      # fails if the files say something else
"""

import argparse
import json
import sys
from math import comb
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


def by_question(rows: list[dict]) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for r in rows:
        out.setdefault(r["id"], {})[r["how"]] = r
    return out


def sign_test(wins: int, losses: int) -> float:
    """How often would luck alone give a result at least this uneven? (exact, two-sided)"""
    n, few = wins + losses, min(wins, losses)
    return min(1.0, 2 * sum(comb(n, k) for k in range(few + 1)) / 2**n)


def against_bm25(rows: list[dict], hows: list[str]) -> str:
    """Counts only the questions on which a mode and BM25 differ. The others say nothing."""
    if "bm25" not in hows or len(hows) < 2:
        return ""
    questions = by_question(rows).values()
    out = ["", "Against BM25, on the same questions:", "",
           "| | Right passage found: only here / only BM25 | p | Right overall: only here / only BM25 | p |",
           "|---|---:|---:|---:|---:|"]  # fmt: skip
    for how in hows[1:]:
        cells = []
        for good in (lambda r: r["found"], lambda r: r["kind"].startswith("right")):
            pairs = [(good(q[how]), good(q["bm25"])) for q in questions]
            wins, losses = pairs.count((True, False)), pairs.count((False, True))
            p = sign_test(wins, losses)
            cells += [f"{wins} / {losses}", "<0.001" if p < 0.001 else f"{p:.3f}"]
        out.append(f"| {NAMES[how]} | " + " | ".join(cells) + " |")
    first = {h: sum(r["place"] == 1 for r in rows if r["how"] == h) for h in hows}
    of = sum(r["source"] is not None for r in rows) // len(hows)
    out += ["", f"Right passage in first place, of {of}: "
            + ", ".join(f"{NAMES[h]} {n}" for h, n in first.items()) + "."]  # fmt: skip
    return "\n".join(out) + "\n"


def differences(rows: list[dict]) -> str:
    """What to read to understand why one mode is ahead."""
    out = ["# Questions on which the modes differ", ""]
    for id, q in by_question(rows).items():
        if len({(r["kind"], r["place"]) for r in q.values()}) == 1:
            continue
        r = next(iter(q.values()))
        out += [f"## {id}: {r['question']}", "", f"Right source: {r['source'] or 'none'}", "",
                "| Mode | Outcome | Place | Answer or reason |", "|---|---|---:|---|"]  # fmt: skip
        for how in (h for h in NAMES if h in q):
            r = q[how]
            said = (r["answer"] if r["outcome"] == "answered" else r["reason"]).replace("|", "\\|")
            out.append(f"| {NAMES[how]} | {r['kind']} | {r['place'] or '-'} | {' '.join(said.split())} |")
        out.append("")
    return "\n".join(out)


def build(folder: Path, labels: Path) -> str:
    rows = load(folder / "raw.jsonl")
    hows = [h for h in NAMES if any(r["how"] == h for r in rows)]
    judged = load(folder / "judge.jsonl")
    ids = {r["id"] for r in rows}
    mine = [x for x in load(labels) if x["id"] in ids]
    return table(rows, hows, NAMES) + against_bm25(rows, hows) + agreement(mine, judged)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--labels", type=Path, default=ROOT / "eval/hand_labels.jsonl")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = build(a.out, a.labels)
    for name, new in (("table.md", text), ("differences.md", differences(load(a.out / "raw.jsonl")))):
        file = a.out / name
        if not a.check:
            file.write_text(new)
        elif not file.exists() or file.read_text() != new:
            sys.exit(f"{file} doesn't match the raw answers")
    print(text)


if __name__ == "__main__":
    main()
