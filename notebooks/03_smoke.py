# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "5"
# ///

# COMMAND ----------

# MAGIC %md
# MAGIC # Five development questions in all four modes

# COMMAND ----------

# MAGIC %pip install -q -r requirements.txt

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %run ./_run

# COMMAND ----------

import json
import tempfile

import measure

with tempfile.TemporaryDirectory() as out:
    rows = measure.ask_all(Path(out), "dev", index, model, search, facts, limit=5)
seen = {}
for r in rows:
    seen.setdefault(r["how"], []).append([r["id"], r["kind"], r["seconds"], r["trace_id"]])
assert not any(r["outcome"] == "failed" for r in rows), seen
dbutils.notebook.exit(json.dumps(seen))
