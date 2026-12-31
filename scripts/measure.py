"""Asks the evaluation questions on Databricks in all four search modes, and scores the traces.

Two steps, both used by notebooks/04_evaluate:

1. `ask_all` asks each question once per mode and saves every answer in a file of its own. When the
   daily quota runs out, run it again: it asks only what is missing. (A volume can't append to a
   file, so one file for all answers wouldn't work there.)
2. `score` gives the traces of those answers to MLflow, one run per mode.
"""

import json
import os
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import mlflow
from evaluate import grade
from mlflow.entities import Feedback
from mlflow.genai.scorers import scorer

from copilot import answer, config
from copilot.answer import MODES, Result, holds

ROOT = Path(__file__).parents[1]
CANT_READ = "the model's answer can't be read"
SPLITS = ["dev", "heldout", "own_words"]
GIVE_UP = 4  # failures in a row; then the quota is probably used up


def load_questions(split: str) -> list[dict]:
    """`split` is dev, heldout or own_words."""
    files = [ROOT / "eval/questions.jsonl", ROOT / "eval/own_words.jsonl"]
    lines = [line for f in files for line in f.read_text().splitlines()]
    return [q for q in map(json.loads, lines) if q["split"] == split]


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def place(q: dict, found: list[str], index) -> int | None:
    """Where the right passage is in the list: 1 is first, None is not there."""
    if q["source"] is None:
        return None
    # grade() says if the right passage is in a list, so ask it about one passage at a time.
    one = (grade(q, Result("unknown", "", [i]), index)["found"] for i in found)
    return next((n for n, right in enumerate(one, 1) if right), None)


def is_final(row: dict) -> bool:
    """An answer that can't be read is the model's fault and counts. An outage doesn't."""
    return row["outcome"] != "failed" or row["reason"] == CANT_READ


def saved(out: Path) -> list[dict]:
    order = {q["id"]: n for n, q in enumerate(sum(map(load_questions, SPLITS), []))}
    rows = [json.loads(f.read_text()) for f in (out / "answers").glob("*.json")]
    return sorted(rows, key=lambda r: (order[r["id"]], MODES.index(r["how"])))


def ask_all(out: Path, split: str, index, model, search, facts: dict,
            hows: list[str] = MODES, limit: int | None = None) -> list[dict]:  # fmt: skip
    """`facts` goes into the manifest. A run can only be continued with the same facts."""
    if split != "dev" and (not facts["commit"] or facts["uncommitted_changes"] is not False):
        raise SystemExit(f"the {split} questions need a clean commit")
    if split == "dev" and out.name == "results":
        raise SystemExit("results/ is for the held-out questions")
    questions = load_questions(split)[:limit]
    manifest = {
        "split": split, "questions": len(questions), "passages": len(index.passages), "modes": hows,
        **facts, "chat_model": model.name, "embedding_model": config.EMBED,
        "index_name": config.INDEX, "mlflow": version("mlflow"),
        "ai_search": version("databricks-ai-search"),
    }  # fmt: skip
    (out / "answers").mkdir(parents=True, exist_ok=True)
    file = out / "manifest.json"
    if file.exists():
        old = json.loads(file.read_text())
        if changed := [k for k in manifest if old.get(k) != manifest[k]]:
            raise SystemExit(f"{out} holds another run: {', '.join(changed)} changed")
        manifest = {**old, "continued": [*old["continued"], now()]}
    else:
        manifest |= {"started": now(), "continued": []}
    file.write_text(json.dumps(manifest, indent=2) + "\n")

    failures = 0
    for n, q in enumerate(questions):
        # Another order each time, so that no mode always goes first.
        for how in hows[n % len(hows) :] + hows[: n % len(hows)]:
            f = out / "answers" / f"{q['id']}-{how}.json"
            if f.exists() and is_final(json.loads(f.read_text())):
                continue
            model.calls = []
            r = answer.ask(index, model, q["question"], how, search)
            row = {**q, "how": how, **r.as_dict(), **grade(q, r, index),
                   "place": place(q, r.passages, index),
                   "tokens": sum(c["tokens_in"] + c["tokens_out"] for c in model.calls),
                   "model_output": [c["output"] for c in model.calls],
                   "trace_id": mlflow.get_last_active_trace_id(thread_local=True)}  # fmt: skip
            f.write_text(json.dumps(row) + "\n")
            if not row["kind"].startswith("right"):
                print(q["id"], how, row["kind"], "found" if row["found"] else "-", "|",
                      q["question"], "|", r.answer[:120], "|", r.reason, "|", r.quote or "", "|",
                      ", ".join(r.passages), flush=True)  # fmt: skip
            failures = 0 if is_final(row) else failures + 1
            if failures == GIVE_UP:
                raise SystemExit(f"{GIVE_UP} failures in a row ({r.reason}). Run it again later.")
    rows = saved(out)
    if missing := len(questions) * len(hows) - sum(is_final(r) for r in rows):
        raise SystemExit(f"{missing} answers are still missing. Run it again.")
    (out / "raw.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    manifest["finished"] = now()
    file.write_text(json.dumps(manifest, indent=2) + "\n")
    return rows


def ask_judge(row: dict, index) -> Feedback:
    """MLflow's judge: do the five passages support the answer?"""
    from mlflow.genai.judges import is_grounded

    passages = [{"content": index.by_id[i].text} for i in row["passages"]]
    return is_grounded(request=row["question"], response=row["answer"], context=passages)


def score(out: Path, rows: list[dict], index, judge=ask_judge) -> None:
    """One MLflow run per mode. The grades come from code; `judge` only looks at answers."""
    os.environ.setdefault("MLFLOW_GENAI_EVAL_MAX_WORKERS", "1")  # to stay inside the free quota
    manifest = json.loads((out / "manifest.json").read_text())
    by_key = {(r["id"], r["how"]): r for r in rows}
    said = []

    for how in manifest["modes"]:

        def row_of(expectations, how=how):
            return by_key[expectations["qid"], how]

        @scorer
        def kind(outputs, expectations, row_of=row_of):
            return grade(row_of(expectations), Result(**outputs), index)["kind"]

        @scorer
        def right(outputs, expectations, row_of=row_of):
            return grade(row_of(expectations), Result(**outputs), index)["kind"].startswith("right")

        @scorer
        def quote_in_passage(outputs):
            if outputs["outcome"] != "answered":
                return None
            return holds(index.by_id[outputs["cited"]], outputs["quote"])

        @scorer
        def grounded(outputs, expectations, row_of=row_of, how=how):
            if outputs["outcome"] != "answered":
                return None
            f = judge(row_of(expectations), index)
            if f.error is None:
                said.append({"id": expectations["qid"], "how": how, "grounded": f.value == "yes",
                             "why": f.rationale})  # fmt: skip
            return f

        data = [{"trace": mlflow.get_trace(r["trace_id"]),
                 "expectations": {"qid": r["id"], "answerable": r["source"] is not None}}
                for r in rows if r["how"] == how]  # fmt: skip
        with mlflow.start_run(run_name=f"{how}-{manifest['split']}"):
            mlflow.log_params({k: manifest[k] for k in ("split", "commit", "chat_model",
                                                        "embedding_model")} | {"how": how})  # fmt: skip
            scorers = [kind, right, quote_in_passage, *([grounded] if judge else [])]
            mlflow.genai.evaluate(data=data, scorers=scorers)
    if judge:
        said.sort(key=lambda r: (r["how"], r["id"]))
        (out / "judge.jsonl").write_text("".join(json.dumps(r) + "\n" for r in said))
