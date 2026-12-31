"""Shows the answers of one mode one by one and saves what a person thinks of them.

    uv run python scripts/label.py --how native

It doesn't show the grade or what the judge said, so that they can't influence anybody.
"""

import argparse
import json
from pathlib import Path

from table import NAMES, load

from copilot.index import read

ROOT = Path(__file__).parents[1]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--how", choices=list(NAMES), required=True)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--labels", type=Path, default=ROOT / "eval/hand_labels.jsonl")
    a = p.parse_args()
    text = {p.id: p for p in read(ROOT / "corpus")[0]}
    done = {(x["id"], x["how"]) for x in load(a.labels)}
    todo = [r for r in load(a.out / "raw.jsonl")
            if r["how"] == a.how and r["outcome"] == "answered" and (r["id"], a.how) not in done]  # fmt: skip
    for n, r in enumerate(todo, 1):
        cited = text[r["cited"]]
        print(f"\n{'=' * 80}\n{n} of {len(todo)}   {r['id']}\n\nQUESTION  {r['question']}\n\n"
              f"PASSAGE   {cited.id}\n{cited.title}\n\n{cited.text}\n\n"
              f"ANSWER    {r['answer']}\n")  # fmt: skip
        while (say := input("Does the passage answer the question, and the answer say the same?"
                            " y / n / q to stop: ").strip().lower()) not in ("y", "n", "q"):  # fmt: skip
            pass
        if say == "q":
            break
        note = input("Why? (may stay empty) ").strip()
        with a.labels.open("a") as f:
            f.write(json.dumps({"id": r["id"], "how": a.how, "answers": say == "y", "note": note}) + "\n")


if __name__ == "__main__":
    main()
