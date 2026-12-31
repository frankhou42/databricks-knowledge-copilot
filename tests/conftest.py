import os

import mlflow
import pytest

os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
for name in ("DATABRICKS_HOST", "DATABRICKS_RUNTIME_VERSION", "COPILOT_HOW"):
    os.environ.pop(name, None)  # no test here may reach a workspace


@pytest.fixture(autouse=True)
def quiet():
    """Most tests don't look at traces, and shouldn't leave any."""
    mlflow.tracing.disable()


@pytest.fixture
def traces(tmp_path, monkeypatch):
    """A place of its own for the traces of one test."""
    monkeypatch.setenv("MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "false")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{tmp_path}/mlflow.db")
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path}/mlflow.db")
    mlflow.set_experiment("test")
    mlflow.tracing.enable()
    yield
    mlflow.tracing.disable()
    mlflow.set_tracking_uri(None)
