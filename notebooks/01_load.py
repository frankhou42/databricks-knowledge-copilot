# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "5"
# ///

# COMMAND ----------

# MAGIC %md
# MAGIC # The passages, as a Delta table
# MAGIC Cut by the same code as in the original, so that the IDs are the same. Can run again: it writes only if something changed.

# COMMAND ----------

import json
import sys
from pathlib import Path

sys.path.insert(0, "../src")
from copilot import config
from copilot.index import read

# COMMAND ----------

passages, broken = read(Path("../corpus").resolve())
expected = json.loads(Path("../eval/original/manifest.json").read_text())["passages"]
assert not broken, broken
assert len(passages) == expected, f"{len(passages)} passages, but the original had {expected}"
assert len({p.id for p in passages}) == len(passages), "an ID appears twice"
assert all(p.text.strip() for p in passages), "a passage is empty"

# COMMAND ----------

spark.sql(f"CREATE SCHEMA IF NOT EXISTS {config.SCHEMA}")
spark.sql(f"""
CREATE TABLE IF NOT EXISTS {config.TABLE} (
  id          STRING NOT NULL,
  page        STRING NOT NULL,
  title       STRING NOT NULL,
  text        STRING NOT NULL,
  search_text STRING NOT NULL
) TBLPROPERTIES (delta.enableChangeDataFeed = true)""")

rows = [(p.id, p.page, p.title, p.text, f"{p.title}\n{p.text}") for p in passages]
there = [
    tuple(r) for r in spark.table(config.TABLE).select("id", "page", "title", "text", "search_text").collect()
]
changed = sorted(there) != sorted(rows)
if changed:
    new = spark.createDataFrame(rows, "id string, page string, title string, text string, search_text string")
    new.write.insertInto(config.TABLE, overwrite=True)

# COMMAND ----------

count, ids = spark.sql(f"SELECT count(*), count(DISTINCT id) FROM {config.TABLE}").first()
assert (count, ids) == (expected, expected), (count, ids)
dbutils.notebook.exit(json.dumps({"table": config.TABLE, "rows": count, "written": changed}))
