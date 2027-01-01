# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "5"
# ///

# COMMAND ----------

# MAGIC %md
# MAGIC # The evaluation
# MAGIC `split` is `dev`, `heldout` or `own_words`. The answers go to the volume `results`, in a folder named after the split and the commit. If the quota runs out, start it again with the same settings.

# COMMAND ----------

# MAGIC %pip install -q -r requirements.txt

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.dropdown("split", "dev", ["dev", "heldout", "own_words"])
dbutils.widgets.text("modes", "bm25 vector rrf native")
dbutils.widgets.dropdown("judge", "yes", ["yes", "no"])

# COMMAND ----------

# MAGIC %run ./_run

# COMMAND ----------

import json

import measure

split = dbutils.widgets.get("split")
out = Path(config.VOLUME) / f"{split}-{(facts['commit'] or 'none')[:7]}"
rows = measure.ask_all(out, split, index, model, search, facts, dbutils.widgets.get("modes").split())

# COMMAND ----------

mlflow.flush_trace_async_logging()
judge = measure.ask_judge if dbutils.widgets.get("judge") == "yes" else None
measure.score(out, rows, index, judge)

# COMMAND ----------

import table

text = table.build(out, ROOT / "eval/hand_labels.jsonl")
print(text)
dbutils.notebook.exit(json.dumps({"folder": str(out), "table": text}))
