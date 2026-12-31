"""The parts that are new on Databricks, with a stand-in for the search index and the model."""

import json
from pathlib import Path
from types import SimpleNamespace

import evaluate
import measure
import mlflow
import pytest
import table
from fastapi.testclient import TestClient
from mlflow.entities import Feedback
from test_copilot import PAGES, Fake, reply

from copilot import answer, api, config
from copilot.databricks_model import DatabricksModel
from copilot.index import Index, read, split
from copilot.model import ModelError
from copilot.search import Search, SearchError, connect

ROOT = Path(__file__).parents[1]
Q = "At what pressure does the pump start?"


@pytest.fixture
def index(tmp_path):
    folder = tmp_path / "corpus"
    folder.mkdir()
    for name, text in PAGES.items():
        (folder / name).write_text(text)
    for i in range(12):
        (folder / f"note{i:02d}.md").write_text(f"# Note {i}\n\nThe valve is number {i}.\n")
    return Index(read(folder)[0])


class FakeIndex:
    """What AI Search returns: rows of an ID and a score."""

    def __init__(self, ann=("fan.md#1", "pump.md#1"), hybrid=("pump.md#2", "fan.md#1"), error=None):
        self.lists, self.error, self.asked = {"ann": ann, "hybrid": hybrid}, error, []

    def similarity_search(self, query_text, columns, num_results, query_type):
        self.asked.append((query_text, columns, num_results, query_type))
        if self.error:
            raise self.error
        rows = [[i, 0.5] for i in self.lists[query_type]][:num_results]
        return {"manifest": {}, "result": {"row_count": len(rows), "data_array": rows} if rows else {}}


NOTES = [f"note{i:02d}.md#1" for i in range(12)]


# --- the four modes ----------------------------------------------------------------


def test_each_mode_uses_its_own_search(index):
    ann, hybrid = NOTES[:9], NOTES[9:] + NOTES[:6]

    def found(how):
        fake = FakeIndex(ann, hybrid)
        return answer.retrieve(index, None, Q, how, Search(fake)), fake.asked

    ids, asked = found("bm25")
    assert ids[0] == "pump.md#1" and asked == [] and not set(ids) & set(NOTES)
    assert found("vector") == (ann[:5], [(Q, ["id"], 5, "ann")])
    assert found("native") == (hybrid[:5], [(Q, ["id"], 20, "hybrid")])
    ids, asked = found("rrf")
    assert asked == [(Q, ["id"], 20, "ann")]
    # Both lists take turns, the word search first.
    assert ids[:2] == ["pump.md#1", ann[0]] and len(ids) == 5


def test_fusion_puts_what_both_searches_found_first(index):
    fake = FakeIndex(ann=[NOTES[0], "pump.md#1"])
    assert answer.retrieve(index, None, Q, "rrf", Search(fake))[0] == "pump.md#1"


@pytest.mark.parametrize("how", answer.MODES)
def test_every_mode_gives_at_most_five_known_passages(index, how):
    ids = answer.retrieve(index, None, "Which valve is it?", how, Search(FakeIndex(NOTES, NOTES)))
    assert len(ids) == 5 and set(ids) <= set(index.by_id)


def test_an_unknown_mode_is_an_error(index):
    with pytest.raises(ValueError):
        answer.ranked(index, None, Q, "best")


@pytest.mark.parametrize("how", answer.MODES)
def test_every_mode_leads_to_an_answer_with_its_source(index, how):
    fake = FakeIndex(hybrid=("fan.md#1", "pump.md#1"))
    r = answer.ask(index, Fake(reply()), Q, how, Search(fake))
    assert (r.outcome, r.cited, r.quote) == ("answered", "pump.md#1", "The pump starts at 40 bar.")


# --- when something doesn't work ----------------------------------------------------


@pytest.mark.parametrize("how", ["vector", "rrf", "native"])
def test_a_search_that_fails_never_becomes_an_answer(index, how):
    model = Fake(AssertionError("must not be asked"))
    r = answer.ask(index, model, Q, how, Search(FakeIndex(error=TimeoutError())))
    assert r.outcome == "failed" and "TimeoutError" in r.reason
    assert r.answer == "The search isn't available right now. Please try again."


def test_an_index_with_other_passages_is_a_failure(index):
    r = answer.ask(index, Fake(reply()), Q, "vector", Search(FakeIndex(ann=["old.md#7"])))
    assert r.outcome == "failed" and "out of date: it has old.md#7" in r.reason


def test_a_search_without_a_hit_is_no_failure(index):
    model = Fake(AssertionError("must not be asked"))
    r = answer.ask(index, model, Q, "vector", Search(FakeIndex(ann=())))
    assert (r.outcome, r.reason) == ("unknown", "the search found nothing")


def test_without_a_workspace_there_is_no_search():
    with pytest.raises(SearchError, match="no Databricks workspace"):
        connect()


# --- the model ------------------------------------------------------------------------


class FakeApi:
    def __init__(self, content=None, error=None):
        self.content, self.error = content, error
        self.chat = SimpleNamespace(completions=self)

    def create(self, **request):
        self.request = request
        if self.error:
            raise self.error
        message = SimpleNamespace(content=self.content)
        usage = SimpleNamespace(prompt_tokens=7, completion_tokens=3)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def test_the_model_gets_the_prompts_and_the_schema():
    api = FakeApi('{"source": 1}')
    model = DatabricksModel("m", api)
    assert model.ask("sys", "user", answer.ANSWER, 50) == {"source": 1}
    assert api.request["model"] == "m" and api.request["temperature"] == 0
    assert api.request["max_tokens"] == 50
    assert [m["content"] for m in api.request["messages"]] == ["sys", "user"]
    assert api.request["response_format"]["json_schema"]["schema"] == answer.ANSWER
    assert model.calls == [{"output": '{"source": 1}', "tokens_in": 7, "tokens_out": 3}]


def test_text_in_blocks_is_read_without_the_reasoning():
    blocks = [{"type": "reasoning", "text": "hm"}, {"type": "text", "text": '{"a": 1}'}]
    assert DatabricksModel("m", FakeApi(blocks)).ask("", "", {}) == {"a": 1}


@pytest.mark.parametrize("content", ["", '{"source": 1', "Sure! Here it is", "[1]", '"text"', None, []])
def test_bad_json_is_a_failure_and_not_an_answer(index, content):
    r = answer.ask(index, DatabricksModel("m", FakeApi(content)), Q, "bm25")
    assert (r.outcome, r.reason) == ("failed", "the model's answer can't be read")


def test_a_model_error_is_a_failure(index):
    r = answer.ask(index, DatabricksModel("m", FakeApi(error=ConnectionError())), Q, "bm25")
    assert (r.outcome, r.reason) == ("failed", "the model didn't answer (ConnectionError)")


# --- the trace ----------------------------------------------------------------------


def test_the_trace_shows_the_question_the_passages_both_calls_and_the_outcome(index, traces):
    class Two(FakeApi):
        def create(self, **request):
            check = "answers" in request["response_format"]["json_schema"]["schema"]["properties"]
            self.content = json.dumps({"answers": True} if check else reply())
            return super().create(**request)

    answer.ask(index, DatabricksModel("m", Two()), Q, "rrf", Search(FakeIndex()))
    spans = mlflow.get_trace(mlflow.get_last_active_trace_id(thread_local=True)).data.spans
    assert [s.span_type for s in spans] == ["CHAIN", "RETRIEVER", "CHAT_MODEL", "CHAT_MODEL"]
    top, search, first, _ = spans
    assert top.inputs == {"question": Q} and top.outputs["outcome"] == "answered"
    assert top.attributes["how"] == "rrf" and top.attributes["model"] == "m"
    assert "commit" in top.attributes
    assert search.outputs[0] == {"id": "pump.md#1", "page_content": "The pump starts at 40 bar.",
                                 "metadata": {"doc_uri": "pump.md"}}  # fmt: skip
    assert Q in first.inputs["user"] and "40 bar" in first.outputs


# --- the evaluation -------------------------------------------------------------------

QUESTIONS = [
    {"id": "D01", "split": "dev", "question": Q, "source": "pump.md",
     "passage": "starts at 40 bar", "key": r"\b40\b"},
    {"id": "D02", "split": "dev", "question": "Which valve is blue?", "source": None,
     "passage": None, "key": None},
]  # fmt: skip
FACTS = {"commit": "abc1234", "uncommitted_changes": False}


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(measure, "load_questions", lambda s: [q for q in QUESTIONS if q["split"] == s])


class Counting(Fake):
    name = "fake"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.asked = 0

    def ask(self, *a, **k):
        self.asked += 1
        return super().ask(*a, **k)


def test_the_evaluation_asks_once_per_question_and_mode_and_can_go_on(index, tmp_path, small):
    out, search = tmp_path / "dev", Search(FakeIndex())
    broken = Counting(ModelError("the model didn't answer (RateLimitError)"))
    with pytest.raises(SystemExit, match="4 failures in a row"):
        measure.ask_all(out, "dev", index, broken, search, FACTS)
    assert broken.asked == 4 and not (out / "raw.jsonl").exists()

    model = Counting(reply())
    rows = measure.ask_all(out, "dev", index, model, search, FACTS)
    assert [(r["id"], r["how"]) for r in rows] == [(q, h) for q in ("D01", "D02") for h in answer.MODES]
    assert {r["outcome"] for r in rows} != {"failed"}
    before = model.asked
    assert measure.ask_all(out, "dev", index, model, search, FACTS) == rows and model.asked == before
    assert [json.loads(x) for x in (out / "raw.jsonl").read_text().splitlines()] == rows
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["commit"] == "abc1234" and len(manifest["continued"]) == 2


def test_no_mode_always_goes_first_and_all_tokens_count(index, tmp_path, small, monkeypatch):
    order, ask = [], answer.ask

    def spy(index, model, question, how, search):
        order.append((question, how))
        return ask(index, model, question, how, search)

    monkeypatch.setattr(answer, "ask", spy)
    model = DatabricksModel("m", FakeApi(json.dumps(reply() | {"answers": True})))
    rows = measure.ask_all(tmp_path / "dev", "dev", index, model, Search(FakeIndex()), FACTS)
    first = [next(h for q, h in order if q == x["question"]) for x in QUESTIONS]
    assert first == ["bm25", "vector"]
    assert rows[0]["outcome"] == "answered" and rows[0]["tokens"] == 2 * (7 + 3)


def test_a_run_goes_on_only_with_the_same_code_and_model(index, tmp_path, small):
    out, search = tmp_path / "dev", Search(FakeIndex())
    measure.ask_all(out, "dev", index, Counting(reply()), search, FACTS)
    with pytest.raises(SystemExit, match="commit changed"):
        measure.ask_all(out, "dev", index, Counting(reply()), search, {**FACTS, "commit": "other"})


def test_an_answer_that_cant_be_read_counts_and_is_not_asked_again(index, tmp_path, small):
    model = Counting(ModelError(measure.CANT_READ))
    rows = measure.ask_all(tmp_path / "dev", "dev", index, model, Search(FakeIndex()), FACTS)
    assert {r["kind"] for r in rows if r["passages"]} == {"failed"}
    before = model.asked
    measure.ask_all(tmp_path / "dev", "dev", index, model, Search(FakeIndex()), FACTS)
    assert model.asked == before


@pytest.mark.parametrize("facts", [{"commit": "", "uncommitted_changes": False},
                                   {"commit": "a", "uncommitted_changes": True},
                                   {"commit": "a", "uncommitted_changes": None}])  # fmt: skip
def test_held_out_questions_need_a_clean_commit(index, tmp_path, facts):
    with pytest.raises(SystemExit, match="clean commit"):
        measure.ask_all(tmp_path, "heldout", index, Counting(), None, facts)


def test_development_answers_never_go_into_results(index, tmp_path):
    with pytest.raises(SystemExit, match="held-out"):
        measure.ask_all(tmp_path / "results", "dev", index, Counting(), None, FACTS)


def test_mlflow_gets_one_run_per_mode_with_the_grades_from_code(index, tmp_path, small, traces):
    out = tmp_path / "dev"
    rows = measure.ask_all(out, "dev", index, Counting(reply()), Search(FakeIndex()), FACTS)
    seen = []

    def judge(row, index):
        seen.append((row["id"], row["how"]))
        return Feedback(name="grounded", value="no" if row["how"] == "rrf" else "yes", rationale="x")

    measure.score(out, rows, index, judge)
    runs = mlflow.search_runs()
    assert sorted(runs["params.how"]) == sorted(answer.MODES)
    right = dict(zip(runs["params.how"], runs["metrics.right/mean"], strict=True))
    for how in answer.MODES:
        mine = [r["kind"].startswith("right") for r in rows if r["how"] == how]
        assert right[how] == sum(mine) / len(mine), how
    answered = {(r["id"], r["how"]) for r in rows if r["outcome"] == "answered"}
    assert set(seen) == answered and len(seen) == len(answered)  # never a refusal
    said = [json.loads(x) for x in (out / "judge.jsonl").read_text().splitlines()]
    assert {(j["how"], j["grounded"]) for j in said} >= {("rrf", False), ("bm25", True)}


def test_the_table_can_be_built_from_the_raw_answers(index, tmp_path, small):
    out, labels = tmp_path / "dev", tmp_path / "labels.jsonl"
    measure.ask_all(out, "dev", index, Counting(reply()), Search(FakeIndex()), FACTS)
    text = table.build(out, labels)
    assert text.startswith("| | BM25 | Vector | BM25 and vector | AI Search hybrid |")
    assert "| Right answer with the right source | 1 of 1 (100%) | 1 of 1 (100%) |" in text
    assert "labelled" not in text


def test_the_agreement_with_the_judge_is_a_count():
    def label(id, answers):
        return {"id": id, "how": "native", "answers": answers, "note": ""}

    judged = [
        {"id": i, "how": "native", "grounded": g} for i, g in (("H1", True), ("H2", True), ("H3", False))
    ]
    text = table.agreement(
        [label("H1", True), label("H2", False), label("H3", False), label("H4", True)], judged
    )
    assert "labelled 4 answers. The judge agrees on 2 of 3: both yes 1, both no 1," in text
    assert "only the person yes 0, only the judge yes 1" in text


def test_the_original_table_can_be_built_again():
    folder = ROOT / "eval/original"
    rows = [json.loads(x) for x in (folder / "raw.jsonl").read_text().splitlines()]
    assert evaluate.table(rows, ["bm25", "hybrid"]) == (folder / "table.md").read_text()


# --- the data ----------------------------------------------------------------------------


def test_the_corpus_gives_the_same_passages_as_the_original():
    passages, broken = read(ROOT / "corpus")
    expected = json.loads((ROOT / "eval/original/manifest.json").read_text())["passages"]
    ids = [p.id for p in passages]
    assert broken == [] and len(passages) == expected == len(set(ids)) == 1535
    assert all(p.text.strip() for p in passages)
    # Every passage that the original retrieved is there under the same ID.
    rows = [json.loads(x) for x in (ROOT / "eval/original/raw.jsonl").read_text().splitlines()]
    assert {i for r in rows for i in r["passages"]} <= set(ids)


def test_a_page_is_cut_as_in_the_original():
    rows = [json.loads(x) for x in (ROOT / "eval/original/raw.jsonl").read_text().splitlines()]
    quoted = [r for r in rows if r["outcome"] == "answered"]
    assert len(quoted) > 50
    for r in quoted:
        page = r["cited"].split("#")[0]
        passage = {p.id: p for p in split(page, (ROOT / "corpus" / page).read_text())}[r["cited"]]
        assert answer.holds(passage, r["quote"]), r["id"]


# --- the app ---------------------------------------------------------------------------


@pytest.fixture
def web(tmp_path, monkeypatch, index):
    def make(model, how="native", search=None):
        monkeypatch.setattr(api, "HOW", how)

        def make_search():
            if isinstance(search, Exception):
                raise search
            return Search(search or FakeIndex(hybrid=("fan.md#1", "pump.md#1")))

        return TestClient(api.create_app(tmp_path / "corpus", tmp_path / "data", lambda: model, make_search))

    return make


def test_the_app_searches_in_the_workspace(web):
    with web(Fake(reply())) as c:
        assert c.get("/api/insights").json()["search"] == "native"
        r = c.post("/api/ask", json={"question": Q}).json()
        assert r["outcome"] == "answered" and [p["id"] for p in r["passages"]] == ["fan.md#1", "pump.md#1"]


def test_without_the_index_the_app_uses_the_word_search(web):
    with web(Fake(reply()), search=SearchError("no index")) as c:
        assert c.get("/api/insights").json()["search"] == "bm25"
        assert c.post("/api/ask", json={"question": Q}).json()["outcome"] == "answered"


def test_a_vote_is_on_the_trace_of_its_question(web, traces):
    with web(Fake(reply())) as c:
        first = c.post("/api/ask", json={"question": Q}).json()["id"]
        c.post("/api/ask", json={"question": "Which valve is it?"})
        r = c.post(f"/api/questions/{first}/vote", json={"vote": -1, "note": "too short"}).json()
        assert r == {"ok": True, "on_trace": True}
    by_question = {t.data.spans[0].inputs["question"]: t for t in mlflow.search_traces(return_type="list")}
    (vote,) = by_question[Q].info.assessments
    assert (vote.name, vote.value, vote.rationale) == ("helpful", False, "too short")
    assert by_question["Which valve is it?"].info.assessments == []


def test_a_vote_is_kept_when_the_trace_cant_be_reached(web, traces, monkeypatch):
    def down(**_):
        raise ConnectionError

    with web(Fake(reply())) as c:
        id = c.post("/api/ask", json={"question": Q}).json()["id"]
        monkeypatch.setattr(mlflow, "log_feedback", down)
        r = c.post(f"/api/questions/{id}/vote", json={"vote": 1}).json()
        assert r == {"ok": True, "on_trace": False}
        assert c.get("/api/insights").json()["totals"][0]["up"] == 1


def test_the_app_settings_name_a_real_mode():
    text = (ROOT / "app.yaml").read_text()
    how = text.split("COPILOT_HOW")[1].split('"')[1]
    assert how in answer.MODES and not (ROOT / "requirements.txt").exists()
    assert config.INDEX == "workspace.copilot.passages_index"
