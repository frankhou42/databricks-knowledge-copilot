"""Names of things in the Databricks workspace. Everything can be changed from outside."""

import os

SCHEMA = os.environ.get("COPILOT_SCHEMA", "workspace.copilot")
TABLE = SCHEMA + ".passages"
INDEX = os.environ.get("COPILOT_INDEX", SCHEMA + ".passages_index")
VOLUME = os.environ.get("COPILOT_VOLUME", "/Volumes/" + SCHEMA.replace(".", "/") + "/results")  # results
ENDPOINT = os.environ.get("COPILOT_ENDPOINT", "copilot")
# The same family as the gemma3:4b of the local version. notebooks/00_check shows if it is there.
CHAT = os.environ.get("COPILOT_MODEL", "databricks-gemma-3-12b")
EMBED = os.environ.get("COPILOT_EMBEDDER", "databricks-gte-large-en")
COMMIT = os.environ.get("COPILOT_COMMIT", "")  # for the traces


def in_databricks() -> bool:
    """In a notebook, a job or an app, or somewhere that was told which workspace to use."""
    return bool(os.environ.get("DATABRICKS_HOST") or os.environ.get("DATABRICKS_RUNTIME_VERSION"))
