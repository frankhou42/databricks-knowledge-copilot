"""Draws the passages that the "own words" questions were written from.

    uv run python scripts/draw_passages.py

One random passage from each of 48 random pages that no older question uses. Drawing them keeps the
writer from choosing passages that suit one of the searches. No search is involved.
"""

import json
import random
import re
from pathlib import Path

from copilot.index import read

ROOT = Path(__file__).parents[1]
SEED, PAGES = 2027, 48


def draw() -> list:
    lines = (ROOT / "eval/questions.jsonl").read_text().splitlines()
    used = {json.loads(x)["source"] for x in lines}
    by_page: dict[str, list] = {}
    for p in read(ROOT / "corpus")[0]:
        prose = re.sub(r"```.*?(```|$)", " ", p.text, flags=re.S)
        if p.page not in used and len(re.findall(r"[a-z]{2,}", prose)) >= 60:
            by_page.setdefault(p.page, []).append(p)
    rng = random.Random(SEED)
    return [rng.choice(by_page[page]) for page in rng.sample(sorted(by_page), PAGES)]


if __name__ == "__main__":
    for n, p in enumerate(draw(), 1):
        print(f"--- {n} {p.id}\n{p.title}\n{p.text}\n")
