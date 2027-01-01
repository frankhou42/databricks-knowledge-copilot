# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "5"
# ///

# COMMAND ----------

# MAGIC %md
# MAGIC # What does this workspace offer?
# MAGIC Nothing here changes anything, except that the schema `workspace.copilot` is created. Every check runs, also when an earlier one failed.

# COMMAND ----------

# MAGIC %pip install -q -r requirements.txt

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import json
import platform
import sqlite3
import sys
import traceback

sys.path.insert(0, "../src")
import mlflow
from databricks.sdk import WorkspaceClient

from copilot import answer, config
from copilot.databricks_model import DatabricksModel, client
from copilot.index import Index, Passage

mlflow.tracing.disable()
report = {"python": platform.python_version(), "mlflow": mlflow.__version__}


def check(name, f):
    try:
        report[name] = f()
    except Exception as e:
        report[name] = f"FAILED {type(e).__name__}: {str(e)[:300]}"
        traceback.print_exc()
    print(name, "->", report[name])


# COMMAND ----------

check("schema", lambda: spark.sql(f"CREATE SCHEMA IF NOT EXISTS {config.SCHEMA}") and "ok")
endpoints = []


def models():
    global endpoints
    endpoints = list(WorkspaceClient().serving_endpoints.list())
    return {e.name: e.task for e in endpoints}


check("models", models)

# COMMAND ----------

# Which chat models give JSON for the schema of the answer prompt? Gemma first, then Llama.
listed = [e.name for e in endpoints]
wanted = dict.fromkeys([config.CHAT, "databricks-gemma-3-12b", "databricks-meta-llama-3-3-70b-instruct",
                        "databricks-meta-llama-3-1-8b-instruct", "databricks-gpt-oss-20b"])  # fmt: skip
for name in [w for w in wanted if w in listed]:

    def chat(name=name):
        p = "[1] Pump\nThe pump starts at 40 bar.\n\nQuestion: At what pressure does the pump start?"
        out = DatabricksModel(name).ask(answer.ANSWER_SYSTEM, p, answer.ANSWER)
        assert out["source"] == 1 and "40" in out["answer"], out
        return out

    check(f"chat {name}", chat)

# COMMAND ----------

check("embedding length", lambda: len(client().embeddings.create(
    model=config.EMBED, input="a message queue").data[0].embedding))  # fmt: skip
check("fts5", lambda: [sqlite3.sqlite_version, Index(
    [Passage("a#1", "a", "Pump", "It starts at 40 bar."), Passage("b#1", "b", "Fan", "uart_poll_in")]
).bm25("What does uart_poll_in do?", 5)])  # fmt: skip


def judge():
    from mlflow.genai.judges import is_grounded

    f = is_grounded(request="At what pressure does the pump start?", response="At 40 bar.",
                    context=[{"content": "The pump starts at 40 bar."}])  # fmt: skip
    assert f.value == "yes", f
    return "ok"


check("groundedness judge", judge)

# COMMAND ----------

dbutils.notebook.exit(json.dumps(report, default=str))
