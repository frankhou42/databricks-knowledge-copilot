"""Every notebook from start to end, and scripts/workspace.py, against the stand-in server."""

import json
import os
import subprocess
import sys
from pathlib import Path

import fake_databricks
import pytest
import workspace
from databricks.sdk import WorkspaceClient

ROOT = Path(__file__).parents[1]
COMMIT = "a" * 40


@pytest.fixture(scope="module")
def server():
    s = fake_databricks.start()
    yield s
    s.shutdown()


@pytest.fixture
def env(server, tmp_path):
    server.seen.clear()
    server.missing.clear()
    server.job = "SUCCESS"
    keep = {
        k: v for k, v in os.environ.items() if not k.startswith(("DATABRICKS", "COPILOT", "OPENAI", "MLFLOW"))
    }
    return keep | {
        "HOME": str(tmp_path), "FAKE_TABLE": str(tmp_path / "table.json"),
        "COPILOT_VOLUME": str(tmp_path / "volume"), "PYTHONDONTWRITEBYTECODE": "1",
        "MLFLOW_TRACKING_URI": f"sqlite:///{tmp_path}/mlflow.db",
        "DATABRICKS_HOST": f"http://127.0.0.1:{server.server_port}",
        "DATABRICKS_TOKEN": fake_databricks.TOKEN,  # a notebook has the token of the person
    }  # fmt: skip


def notebook(env, name, *settings, fails=False):
    r = subprocess.run([sys.executable, str(ROOT / "tests/run_notebook.py"), name, *settings],
                       env=env, capture_output=True, text=True, timeout=300)  # fmt: skip
    if fails:
        assert r.returncode, r.stdout[-2000:]
        return r.stdout + r.stderr
    assert r.returncode == 0, (r.stdout + r.stderr)[-5000:]
    return r.stdout.split("\nEXIT ")[1].strip()


def test_every_notebook_asks_for_python_3_12():
    """Without this, a job gets environment 2 with Python 3.11, where pip never finishes."""
    for f in (ROOT / "notebooks").glob("0*.py"):
        head = f.read_text().split("# COMMAND")[0].splitlines()
        assert head[1:5] == [
            "# /// script", "# [tool.databricks.environment]", '# environment_version = "5"', "# ///"], f  # fmt: skip


def test_00_reports_every_check(env):
    report = json.loads(notebook(env, "00_check"))
    assert report["schema"] == "ok" and report["embedding length"] == 1024
    assert report["chat databricks-gemma-3-12b"]["source"] == 1 and report["fts5"][1] == ["b#1"]
    # There is no judge here. A failed check must not stop the others.
    assert report["groundedness judge"].startswith("FAILED")


def test_01_and_02_can_run_twice(env, server):
    assert json.loads(notebook(env, "01_load"))["written"] is True
    again = json.loads(notebook(env, "01_load"))
    assert (again["rows"], again["written"]) == (1535, False)

    server.missing.update({"copilot", "workspace.copilot.passages_index"})
    assert json.loads(notebook(env, "02_index"))["created"] == ["endpoint", "index"]
    (made,) = [
        b for m, p, b in server.seen if (m, p) == ("POST", "/api/2.0/vector-search/endpoints/copilot/indexes")
    ]
    assert made["delta_sync_index_spec"]["source_table"] == "workspace.copilot.passages"
    assert json.loads(notebook(env, "02_index"))["created"] == []
    assert [p for m, p, _ in server.seen if m == "POST"][-1].endswith("/sync")


def test_03_and_05(env):
    seen = json.loads(notebook(env, "03_smoke", f"commit={COMMIT}"))
    assert {how: len(rows) for how, rows in seen.items()} == dict.fromkeys(
        ["bm25", "vector", "rrf", "native"], 5
    )
    assert " passed" in notebook(env, "05_live_tests", f"commit={COMMIT}")


def test_04_from_the_answers_to_the_table(env, tmp_path, server):
    args = ["split=own_words", "judge=no", f"commit={COMMIT}", "model=another-model"]
    out = json.loads(notebook(env, "04_evaluate", *args))
    folder = Path(out["folder"])
    assert folder == tmp_path / "volume" / "own_words-aaaaaaa"
    rows = [json.loads(x) for x in (folder / "raw.jsonl").read_text().splitlines()]
    assert len(rows) == 48 * 4 and all(r["trace_id"] for r in rows)
    assert json.loads((folder / "manifest.json").read_text())["chat_model"] == "another-model"
    assert "Against BM25" in out["table"]

    # Again: nothing is missing, so no question is asked twice.
    server.seen.clear()
    notebook(env, "04_evaluate", *args)
    assert not [p for _, p, _ in server.seen if p.endswith(("/query", "/completions"))]


def test_04_by_hand_takes_only_development_questions(env, tmp_path):
    assert "need a clean commit" in notebook(env, "04_evaluate", "split=heldout", "judge=no", fails=True)
    notebook(env, "04_evaluate", "split=dev", "judge=no", "modes=bm25")
    assert (tmp_path / "volume/dev-ccccccc/raw.jsonl").exists()


@pytest.fixture
def client(env, monkeypatch):
    for k in list(os.environ):
        if k.startswith("DATABRICKS"):
            monkeypatch.delenv(k)
    for k in ("HOME", "DATABRICKS_HOST", "DATABRICKS_TOKEN"):
        monkeypatch.setenv(k, env[k])
    monkeypatch.setattr(workspace, "commit_of", lambda ref: COMMIT)
    return WorkspaceClient()


def test_a_job_takes_the_code_from_the_commit(client, server, capsys):
    workspace.run(client, "04_evaluate", {"split": "dev"}, "HEAD")
    (sent,) = [b for _, p, b in server.seen if p.endswith("/submit")]
    assert sent["git_source"] == {"git_url": workspace.REPO, "git_provider": "gitHub", "git_commit": COMMIT}
    task = sent["tasks"][0]["notebook_task"]
    assert task["source"] == "GIT" and task["notebook_path"] == "notebooks/04_evaluate"
    assert (ROOT / (task["notebook_path"] + ".py")).exists()
    assert task["base_parameters"]["commit"] == COMMIT and task["base_parameters"]["split"] == "dev"
    assert "THE TABLE" in capsys.readouterr().out


def test_a_failed_job_says_why(client, server):
    server.job = "FAILED"
    with pytest.raises(SystemExit, match="(?s)it broke.*line 7"):
        workspace.run(client, "00_check", {}, "HEAD")


def test_fetch_goes_on_without_a_judge(client, tmp_path, capsys):
    workspace.fetch(client, "heldout-aaaaaaa", tmp_path / "results")
    assert sorted(f.name for f in (tmp_path / "results").iterdir()) == ["manifest.json", "raw.jsonl"]
    assert "judge.jsonl isn't there" in capsys.readouterr().out


@pytest.mark.parametrize("first", [True, False])
def test_deploy_creates_or_updates_the_app(client, server, capsys, first):
    server.missing.update({"app"} if first else set())
    workspace.deploy(client, "deploy")
    calls = [(m, p) for m, p, _ in server.seen if m != "GET"]
    made = [("POST", "/api/2.0/apps")] if first else [("PATCH", "/api/2.0/apps/copilot")]
    assert calls[0][0] == made[0][0] and calls[0][1].split("?")[0] == made[0][1]
    body = next(b for m, _, b in server.seen if m != "GET")
    assert {r["name"] for r in body["resources"]} == {"index", "model", "experiment"}
    sent = [b for m, p, b in server.seen if m == "POST" and p.endswith("/deployments")]
    assert sent[0]["git_source"] == {"commit": COMMIT}
    assert "https://app.example" in capsys.readouterr().out
