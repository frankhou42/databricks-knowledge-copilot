# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "5"
# ///

# COMMAND ----------

# MAGIC %md
# MAGIC # The tests that need the workspace

# COMMAND ----------

# MAGIC %pip install -q -r requirements.txt

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %run ./_run

# COMMAND ----------

import io
from contextlib import redirect_stdout

import pytest

sys.dont_write_bytecode = True
said = io.StringIO()
with redirect_stdout(said):
    code = pytest.main([str(ROOT / "tests_live"), "-q", "-p", "no:cacheprovider"])
print(said.getvalue())
assert code == 0, said.getvalue()[-3000:]
dbutils.notebook.exit(said.getvalue()[-500:])
