import json
from pathlib import Path

import evaluate
import numpy as np
import pytest
from fastapi.testclient import TestClient

from copilot import answer
from copilot.api import create_app, vectors
from copilot.index import Index, fuse, read
from copilot.model import ModelError, Ollama

ROOT = Path(__file__).parents[1]
PAGES = {
    "pump.md": "# Pump\n\nThe pump starts at 40 bar.\n\n## Oil\n\nChange the oil every 500 hours.\n",
    "fan.md": "# Fan\n\nThe fan turns at 900 rpm. It needs no oil.\n",
}


@pytest.fixture
def corpus(tmp_path):
    folder = tmp_path / "corpus"
    folder.mkdir()
    for name, text in PAGES.items():
        (folder / name).write_text(text)
    return folder


class Fake:
    """A model with one prepared answer. Its vectors count a few words."""

    embedder = "fake"

    def __init__(self, reply=None, embeds=True, verdict=True):
        self.reply, self.embeds, self.calls, self.seen = reply, embeds, [], ""
        self.verdict = verdict  # what the second look says

    def embed(self, texts, kind):
        if not self.embeds:
            raise ModelError("the model didn't answer (ConnectError)")
        words = ["pump", "bar", "oil", "fan", "rpm"]
        v = np.array([[t.lower().count(w) + 0.01 for w in words] for t in texts], np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def ask(self, system, user, schema, limit=0):
        if "answers" in schema["properties"]:
            self.checked = user
            return {"answers": self.verdict}
        self.seen = user
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def reply(source=1, quote="The pump starts at 40 bar.", text="At 40 bar."):
    return {"source": source, "quote": quote, "answer": text}


NOTHING = reply(0, "", "")


def ask(corpus, model, question="At what pressure does the pump start?", how="hybrid"):
    passages, _ = read(corpus)
    index = Index(passages, Fake().embed([p.text for p in passages], "document"))
    return answer.ask(index, model, question, how)


# --- answers -------------------------------------------------------------------


@pytest.mark.parametrize("how", ["bm25", "hybrid"])
def test_a_known_question_gives_the_answer_with_its_source(corpus, how):
    r = ask(corpus, Fake(reply()), how=how)
    assert (r.outcome, r.answer, r.cited) == ("answered", "At 40 bar.", "pump.md#1")
    assert r.quote == "The pump starts at 40 bar."


@pytest.mark.parametrize("bad, why", [
    (NOTHING, "found no answer"),
    (reply(source=0), "found no answer"),
    (reply(source=9), "wasn't retrieved"),
    (reply(source=-1), "wasn't retrieved"),
    (reply(source="1"), "wasn't retrieved"),
    (reply(source=True), "wasn't retrieved"),
    (reply(quote="The pump starts at 60 bar."), "not in the passages"),
    (reply(quote="bar"), "no quote"),
    (reply(quote=None), "no quote"),
    (reply(text="  "), "no answer"),
    ({}, "no answer"),
])  # fmt: skip
def test_an_answer_without_support_becomes_i_dont_know(corpus, bad, why):
    r = ask(corpus, Fake(bad))
    assert (r.outcome, r.answer, r.cited) == ("unknown", answer.DONT_KNOW, None)
    assert why in r.reason


@pytest.mark.parametrize("verdict", [False, None, "true", 1])
def test_a_true_quote_that_doesnt_answer_the_question_is_not_an_answer(corpus, verdict):
    model = Fake(reply(), verdict=verdict)
    r = ask(corpus, model)
    assert (r.outcome, r.answer, r.cited) == ("unknown", answer.DONT_KNOW, None)
    assert "the check" in r.reason
    assert "At 40 bar." in model.checked and "The pump starts at 40 bar." in model.checked


def test_a_wrong_number_with_a_true_quote_cites_the_real_passage(corpus):
    r = ask(corpus, Fake(reply(source=2)))
    assert r.cited == "pump.md#1"


def test_a_name_that_is_only_in_a_heading_is_mentioned(corpus):
    (corpus / "sap.md").write_text("# SAP\n\nIt reads the pressure every minute.\n")
    index = Index(read(corpus)[0])
    assert index.never_mentioned("Does the pump use SAP or ERP?") == ["ERP"]


def test_a_quote_may_leave_out_sentences_but_not_change_them(corpus):
    (corpus / "pump.md").write_text("# Pump\n\nIt starts at 40 bar. It is blue. It stops at 9 bar.\n")
    for quote, outcome in (
        ("It starts at 40 bar. It stops at 9 bar.", "answered"),
        ("It starts at 40 bar … It stops at 9 bar.", "answered"),
        ("It starts at 40 bar. It stops at 8 bar.", "unknown"),
        ("It starts at 9 bar.", "unknown"),
        ("... ... ...", "unknown"),
    ):
        assert ask(corpus, Fake(reply(quote=quote))).outcome == outcome, quote


def test_a_name_that_no_document_has_is_told_without_asking_the_model(corpus):
    model = Fake(AssertionError("must not be asked"))
    r = ask(corpus, model, "How does the pump talk to SAP?")
    assert (r.outcome, r.answer) == ("unknown", "I don't know. The documents never mention “SAP”.")
    # Names that are there in another spelling, the first word, and "I" are no reason to refuse.
    for q in ("Should I oil the FAN?", "Pressure of all Pumps?", "PUMP pressure?"):
        assert ask(corpus, Fake(reply()), q).outcome == "answered", q


def test_nothing_found_asks_no_model(corpus):
    model = Fake(AssertionError("must not be asked"))
    r = ask(corpus, model, "Where is the station?", how="bm25")
    assert (r.outcome, r.passages) == ("unknown", [])


def test_a_model_that_is_too_slow_is_not_a_missing_answer(corpus):
    r = ask(corpus, Fake(ModelError("the model didn't answer (ReadTimeout)")))
    assert r.outcome == "failed" and "try again" in r.answer and "ReadTimeout" in r.reason


def test_a_real_timeout(monkeypatch):
    """A server that takes the request and never answers."""
    import socket

    with socket.create_server(("127.0.0.1", 0)) as s:
        model = Ollama(url=f"http://127.0.0.1:{s.getsockname()[1]}", timeout=0.2)
        with pytest.raises(ModelError, match="ReadTimeout"):
            model.ask("", "", {})


def test_the_reranker_can_only_choose_what_was_found(corpus):
    class Ranker(Fake):
        def ask(self, system, user, schema, limit=0):
            if "best" in schema["properties"]:
                return {"best": [99, 0, "2", True, 2, 2]}
            return super().ask(system, user, schema)

    r = ask(corpus, Ranker(reply()), how="rerank")
    assert sorted(r.passages) == ["fan.md#1", "pump.md#1", "pump.md#2"]


# --- the index ---------------------------------------------------------------------


def test_broken_and_empty_documents_are_reported_and_skipped(corpus):
    (corpus / "empty.md").write_text("")
    (corpus / "headings.md").write_text("# Only a heading\n")
    (corpus / "binary.md").write_bytes(b"\xff\xfe\x00broken")
    passages, broken = read(corpus)
    assert {p.page for p in passages} == {"pump.md", "fan.md"}
    assert {b["page"]: b["problem"] for b in broken} == {
        "empty.md": "holds no text", "headings.md": "holds no text",
        "binary.md": "can't be read (UnicodeDecodeError)"}  # fmt: skip


def test_no_text_gets_lost(corpus):
    long = "word " * 900 + "\n\n```\n# not a heading\n```\n\n" + "last " * 200
    (corpus / "long.md").write_text(f"# Long\n\n{long}")
    passages = [p for p in read(corpus)[0] if p.page == "long.md"]
    assert " ".join(p.text for p in passages).split() == long.split()
    assert max(len(p.text.split()) for p in passages) <= 2 * 170
    assert {p.title for p in passages} == {"Long"}


def test_a_question_is_not_a_search_expression(corpus):
    index = Index(read(corpus)[0])
    for q in ('pump" OR "fan', "pump NEAR(", "*", "'; DROP TABLE p; --", "text:pump^2"):
        index.bm25(q, 5)
    assert index.bm25("pump", 5)[0].startswith("pump.md")


def test_fusion_prefers_what_both_searches_found():
    assert fuse(["a", "b"], ["b", "c"])[0] == "b"


def test_every_evaluation_answer_is_inside_one_passage():
    passages, broken = read(ROOT / "corpus")
    assert broken == []
    questions = [json.loads(x) for x in (ROOT / "eval/questions.jsonl").read_text().splitlines()]
    assert len(questions) >= 60 and sum(q["source"] is None for q in questions) >= 10

    def flat(t):
        return " ".join(t.replace("*", " ").split())

    for q in questions:
        if q["source"]:
            assert any(flat(q["passage"]) in flat(p.text)
                       for p in passages if p.page == q["source"]), q["id"]  # fmt: skip


# --- over HTTP -----------------------------------------------------------------------


@pytest.fixture
def web(corpus, tmp_path):
    def make(model):
        return TestClient(create_app(corpus, tmp_path / "data", lambda: model))

    return make


def test_ask_vote_and_insights(web):
    with web(Fake(reply())) as c:
        r = c.post("/api/ask", json={"question": "At what pressure does the pump start?"}).json()
        assert r["outcome"] == "answered" and r["cited"] == r["passages"][0]["id"] == "pump.md#1"
        for bad in ({"vote": 5}, {"vote": 0}, {}):
            assert c.post(f"/api/questions/{r['id']}/vote", json=bad).status_code == 422
        down = {"vote": -1, "note": "old number"}
        assert c.post(f"/api/questions/{r['id']}/vote", json=down).status_code == 200
        assert c.post("/api/questions/999/vote", json=down).status_code == 404
        i = c.get("/api/insights").json()
        assert i["pages"] == [{"page": "pump.md", "cited": 1, "up": 0, "down": 1}]
        assert i["notes"][0]["note"] == "old number" and i["totals"][0]["asked"] == 1


def test_unanswered_questions_are_listed_as_gaps(web):
    with web(Fake(NOTHING)) as c:
        for q in ("Which pump is blue?", "which pump is blue? "):
            assert c.post("/api/ask", json={"question": q}).json()["outcome"] == "unknown"
        (gap,) = c.get("/api/insights").json()["gaps"]
        assert gap["asked"] == 2


def test_without_the_embedding_model_the_word_search_still_works(web):
    with web(Fake(reply(), embeds=False)) as c:
        assert c.get("/api/insights").json()["search"] == "bm25"
        r = c.post("/api/ask", json={"question": "At what pressure does the pump start?"}).json()
        assert r["outcome"] == "answered"


def test_questions_have_limits(web):
    with web(Fake(reply())) as c:
        for q in ("", "  ", "x" * 501):
            assert c.post("/api/ask", json={"question": q}).status_code == 422
        assert "script-src 'self'" in c.get("/api/insights").headers["content-security-policy"]


def test_a_failed_model_is_no_gap_and_praise_is_no_complaint(web):
    with web(Fake(ModelError("the model didn't answer (ReadTimeout)"))) as c:
        r = c.post("/api/ask", json={"question": "At what pressure does the pump start?"}).json()
        assert r["outcome"] == "failed"
        i = c.get("/api/insights").json()
        assert i["gaps"] == [] and i["totals"][0]["failed"] == 1 and i["reasons"][0]["n"] == 1
    with web(Fake(reply())) as c:
        r = c.post("/api/ask", json={"question": "At what pressure does the pump start?"}).json()
        c.post(f"/api/questions/{r['id']}/vote", json={"vote": 1})
        assert c.get("/api/insights").json()["pages"] == []


# --- searching by meaning, and the numbers that people will read ----------------------


def test_the_hybrid_search_also_uses_the_meaning_and_gives_five(corpus):
    for i in range(9):
        (corpus / f"note{i}.md").write_text(f"# Note {i}\n\nThe pump is blue, see number {i}.\n")
    for i in range(answer.POOL):  # so many that the search by meaning finds nothing else
        (corpus / f"gauge{i:02d}.md").write_text("# Gauge\n\nbar bar bar\n")
    passages, _ = read(corpus)

    class Bar(Fake):
        def embed(self, texts, kind):
            return super().embed(["bar" if kind == "query" else t for t in texts], kind)

    index = Index(passages, Bar().embed([p.text for p in passages], "document"))
    found = answer.retrieve(index, Bar(), "Which pump is blue?", "hybrid")
    assert len(found) == answer.TOP
    assert {p[:4] for p in found} == {"note", "gaug"}
    assert not any(p.startswith("gauge") for p in index.bm25("Which pump is blue?", 20))


def test_vectors_are_made_again_when_a_document_changes(corpus, tmp_path):
    before = vectors(read(corpus)[0], Fake(), tmp_path / "v")
    (corpus / "fan.md").write_text("# Fan\n\nThe pump and the oil.\n")
    after = vectors(read(corpus)[0], Fake(), tmp_path / "v")
    assert not np.array_equal(before, after)
    assert np.array_equal(after, vectors(read(corpus)[0], Fake(embeds=False), tmp_path / "v"))


@pytest.mark.parametrize("q, outcome, text, cited, passages, kind, found", [
    ("pump", "answered", "At 40 bar.", "pump.md#1", ["pump.md#1"], "right answer", True),
    ("pump", "answered", "At 60 bar.", "pump.md#1", ["pump.md#1"], "wrong", True),
    ("pump", "answered", "At 40 bar.", "fan.md#1", ["fan.md#1", "pump.md#1"], "unsupported", True),
    ("pump", "answered", "At 40 bar.", "pump.md#2", ["pump.md#2"], "right answer", False),
    ("pump", "unknown", "", None, ["fan.md#1"], "missing", False),
    ("pump", "failed", "", None, [], "failed", False),
    (None, "unknown", "", None, ["fan.md#1"], "right refusal", False),
    (None, "answered", "Blue.", "fan.md#1", ["fan.md#1"], "unsupported", False),
])  # fmt: skip
def test_grading(corpus, q, outcome, text, cited, passages, kind, found):
    index = Index(read(corpus)[0])
    question = {"source": "pump.md", "passage": "starts at 40 bar", "key": r"\b40\b"}
    if q is None:
        question = {"source": None, "passage": None, "key": None}
    r = answer.Result(outcome, text, passages, cited)
    assert evaluate.grade(question, r, index) == {"kind": kind, "found": found}
