# Databricks notebook source
# MAGIC %md
# MAGIC What the notebooks 03 and 04 share: the folders, the commit, the index and the experiment.

# COMMAND ----------

import os
import sys
from pathlib import Path

ROOT = Path("..").resolve()
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

dbutils.widgets.text("commit", "", "Commit (a job sets it)")
dbutils.widgets.text("model", "", "Chat model (empty: as in config.py)")
if name := dbutils.widgets.get("model"):
    os.environ["COPILOT_MODEL"] = name


def git_facts() -> dict:
    """A job that takes the code from a tag can't have changes. In a Git folder, nobody can tell."""
    if commit := dbutils.widgets.get("commit"):
        return {"commit": commit, "uncommitted_changes": False}
    from databricks.sdk import WorkspaceClient

    path = str(ROOT).removeprefix("/Workspace")
    repo = next((r for r in WorkspaceClient().repos.list(path_prefix=path)), None)
    return {"commit": repo.head_commit_id if repo else "", "uncommitted_changes": None}


facts = git_facts()
os.environ["COPILOT_COMMIT"] = facts["commit"] or ""

import mlflow

from copilot import config
from copilot.databricks_model import DatabricksModel
from copilot.index import Index, read
from copilot.search import connect

me = spark.sql("SELECT current_user()").first()[0]
mlflow.set_experiment(f"/Users/{me}/copilot-eval")
index = Index(read(ROOT / "corpus")[0])
search = connect()
model = DatabricksModel()
spark.sql(f"CREATE VOLUME IF NOT EXISTS {config.SCHEMA}.results")
