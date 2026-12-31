"""The AI Search index of the workspace (Databricks used to call it Vector Search)."""

import os

from . import config
from .model import ModelError


class SearchError(ModelError):
    """The search didn't answer. That is a failure, and not the same as finding nothing."""


class Search:
    def __init__(self, index):
        self.index = index

    def ids(self, question: str, n: int, query_type: str = "ann") -> list[str]:
        """The IDs of the best passages. `query_type` is "ann" (by meaning) or "hybrid"."""
        try:
            found = self.index.similarity_search(
                query_text=question, columns=["id"], num_results=n, query_type=query_type,
                disable_notice=True)  # fmt: skip
            # Without a hit, there is no data_array at all.
            return [row[0] for row in found["result"].get("data_array") or []]
        except Exception as e:
            raise SearchError(f"the search didn't answer ({type(e).__name__})") from e


def connect(name: str = config.INDEX) -> Search:
    """In an app with the app's own identity, in a notebook with the person's."""
    if not config.in_databricks():
        raise SearchError("no Databricks workspace is set up")
    from databricks.ai_search.client import AISearchClient

    try:
        who = {}
        if secret := os.environ.get("DATABRICKS_CLIENT_SECRET"):
            host = os.environ["DATABRICKS_HOST"]
            who = {
                "workspace_url": host if host.startswith("http") else f"https://{host}",
                "service_principal_client_id": os.environ["DATABRICKS_CLIENT_ID"],
                "service_principal_client_secret": secret,
            }
        return Search(AISearchClient(disable_notice=True, **who).get_index(index_name=name))
    except Exception as e:
        raise SearchError(f"the search index can't be opened ({type(e).__name__})") from e
