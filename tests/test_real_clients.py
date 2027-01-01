"""The real packages of Databricks, talking to a stand-in server.

This finds what the other tests can't: a wrong argument for one of the packages, a wrong header, or a
response in another shape. It doesn't show that the real workspace behaves like the stand-in.
"""

import json
from pathlib import Path

import fake_databricks
import pytest
from fastapi.testclient import TestClient

from copilot import answer, api, config, databricks_model
from copilot.index import Index, read
from copilot.model import ModelError
from copilot.search import SearchError, connect

ROOT = Path(__file__).parents[1]
KNOWN = "What does uart_poll_in return when nothing was received?"


@pytest.fixture(scope="module")
def server():
    s = fake_databricks.start()
    yield s
    s.shutdown()


@pytest.fixture
def workspace(server, monkeypatch, tmp_path):
    """An app in Databricks finds these settings. HOME is empty, so no sign-in of a person is used."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("DATABRICKS_HOST", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("DATABRICKS_CLIENT_ID", fake_databricks.ID)
    monkeypatch.setenv("DATABRICKS_CLIENT_SECRET", fake_databricks.SECRET)
    databricks_model.client.cache_clear()
    server.seen.clear()
    yield server
    databricks_model.client.cache_clear()


@pytest.fixture(scope="module")
def index():
    return Index(read(ROOT / "corpus")[0])


@pytest.mark.parametrize("how, kind", [("vector", "ann"), ("native", "hybrid")])
def test_a_question_goes_through_the_real_clients(workspace, index, how, kind):
    r = answer.ask(index, databricks_model.DatabricksModel(), KNOWN, how, connect())
    assert (r.outcome, r.cited) == ("answered", "docs/hardware/peripherals/uart.md#1"), r
    (query,) = [b for _, path, b in workspace.seen if path.endswith("/query")]
    assert query["query_type"].lower() == kind and query["columns"] == ["id"]
    first, second = [b for method, _, b in workspace.seen if method == "POST"]
    assert first["model"] == config.CHAT and first["temperature"] == 0
    assert first["response_format"]["json_schema"]["schema"]["required"] == answer.ANSWER["required"]
    assert second["response_format"]["json_schema"]["schema"]["required"] == answer.CHECK["required"]


def test_an_error_of_the_model_service_is_a_failure(workspace, index):
    r = answer.ask(index, databricks_model.DatabricksModel(), "Can the uart break?", "native", connect())
    assert r.outcome == "failed" and "BadRequestError" in r.reason


def test_a_wrong_secret_never_reaches_the_reason(workspace, monkeypatch):
    monkeypatch.setenv("DATABRICKS_CLIENT_SECRET", "wrong-secret")
    with pytest.raises(SearchError) as search:
        connect()
    with pytest.raises(ModelError) as model:
        databricks_model.DatabricksModel().ask("", "Question: x", answer.ANSWER)
    assert "wrong-secret" not in str(search.value) + str(model.value)


def test_the_host_may_come_without_https(workspace, monkeypatch):
    """That is how Databricks gives it to an app."""
    from databricks.ai_search import client

    monkeypatch.setenv("DATABRICKS_HOST", "example.cloud.databricks.com")
    seen = {}

    class Spy(client.AISearchClient):
        def __init__(self, **settings):
            seen.update(settings)
            raise ConnectionError

    monkeypatch.setattr(client, "AISearchClient", Spy)
    with pytest.raises(SearchError):
        connect()
    assert seen["workspace_url"] == "https://example.cloud.databricks.com"


def test_the_whole_app_with_its_own_identity(workspace, monkeypatch, tmp_path):
    monkeypatch.setattr(api, "HOW", "native")
    with TestClient(api.create_app(ROOT / "corpus", tmp_path / "data")) as c:
        assert c.get("/api/insights").json()["search"] == "native"
        r = c.post("/api/ask", json={"question": KNOWN}).json()
        assert r["outcome"] == "answered" and r["passages"][0]["page"].endswith("uart.md")
        r = c.post("/api/ask", json={"question": "Which invented fact does the sensor data have?"}).json()
        assert r["outcome"] == "unknown"
        assert fake_databricks.SECRET not in json.dumps(c.get("/api/insights").json())
