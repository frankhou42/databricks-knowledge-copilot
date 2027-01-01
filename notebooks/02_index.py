# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "5"
# ///

# COMMAND ----------

# MAGIC %md
# MAGIC # The AI Search index
# MAGIC Creates the endpoint and the index if they are missing, and brings the index up to date. Can run again.

# COMMAND ----------

# MAGIC %pip install -q -r requirements.txt

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

import json
import sys
import time
from datetime import timedelta

sys.path.insert(0, "../src")
from databricks.ai_search.client import AISearchClient

from copilot import config
from copilot.search import connect

rows = spark.table(config.TABLE).count()
client = AISearchClient(disable_notice=True)
created = []

# COMMAND ----------

if not client.endpoint_exists(config.ENDPOINT):
    client.create_endpoint(name=config.ENDPOINT, endpoint_type="STANDARD")
    created.append("endpoint")
client.wait_for_endpoint(config.ENDPOINT, timeout=timedelta(minutes=45))

if not client.index_exists(config.ENDPOINT, config.INDEX):
    index = client.create_delta_sync_index(
        endpoint_name=config.ENDPOINT,
        source_table_name=config.TABLE,
        index_name=config.INDEX,
        pipeline_type="TRIGGERED",
        primary_key="id",
        embedding_source_column="search_text",
        embedding_model_endpoint_name=config.EMBED,
    )  # the first sync starts by itself
    created.append("index")
    index.wait_until_ready(timeout=timedelta(minutes=60))
else:
    index = client.get_index(endpoint_name=config.ENDPOINT, index_name=config.INDEX)
    index.wait_until_ready(timeout=timedelta(minutes=60))
    index.sync()
    index.wait_until_ready(timeout=timedelta(minutes=60), wait_for_updates=True)

# COMMAND ----------

for _ in range(60):
    status = index.describe()["status"]
    if status.get("ready") and status.get("indexed_row_count") == rows:
        break
    time.sleep(10)
print(status)
assert status.get("indexed_row_count") == rows, (
    f"the index has {status.get('indexed_row_count')} of {rows} rows"
)

search = connect()  # opened anew: right after its creation, an index doesn't know its address
samples = {q: {t: search.ids(q, 3, t) for t in ("ann", "hybrid")} for q in (
    "What does uart_poll_in return when nothing was received?",
    "Can an interrupt handler wait on an empty message queue?",
    "How many volts does a CAN transceiver need?",
)}  # fmt: skip
assert all(ids for found in samples.values() for ids in found.values()), samples
dbutils.notebook.exit(json.dumps({"created": created, "rows": rows, "samples": samples}))
