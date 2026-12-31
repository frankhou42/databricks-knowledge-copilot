"""Needs the workspace, the table and the index. notebooks/05_live_tests runs it there."""

import json
from pathlib import Path

import mlflow
import pytest

from copilot import answer, config
from copilot.databricks_model import DatabricksModel
from copilot.index import Index, read
from copilot.search import connect

ROOT = Path(__file__).parents[1]
QUESTION = "What does uart_poll_in return when nothing was received?"


@pytest.fixture(scope="module")
def index():
    return Index(read(ROOT / "corpus")[0])


@pytest.fixture(scope="module")
def search():
    return connect()


def test_the_index_is_ready_and_complete(search):
    status = search.index.describe()["status"]
    expected = json.loads((ROOT / "eval/original/manifest.json").read_text())["passages"]
    assert status["ready"] and status["indexed_row_count"] == expected


@pytest.mark.parametrize("how", answer.MODES)
def test_every_mode_finds_known_passages(index, search, how):
    ids = answer.retrieve(index, None, QUESTION, how, search)
    assert len(ids) == answer.TOP and set(ids) <= set(index.by_id)


def test_an_answer_and_its_trace(index, search):
    r = answer.ask(index, DatabricksModel(), QUESTION, "native", search)
    assert r.outcome == "answered" and "-1" in r.answer and "uart" in r.cited
    mlflow.flush_trace_async_logging()
    trace = mlflow.get_trace(mlflow.get_last_active_trace_id(thread_local=True))
    kinds = [s.span_type for s in trace.data.spans]
    assert kinds == ["CHAIN", "RETRIEVER", "CHAT_MODEL", "CHAT_MODEL"]
    assert trace.data.spans[0].attributes["model"] == config.CHAT


def test_a_question_that_the_documents_dont_answer(index, search):
    r = answer.ask(index, DatabricksModel(), "How does Zephyr talk to SAP?", "native", search)
    assert r.outcome == "unknown"
