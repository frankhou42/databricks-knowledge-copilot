# Engineering Knowledge Copilot on Databricks

Ask a question about an engineering project's documentation. The answer comes with the sentence it is based on and a link to the page. If the documents don't say it, the copilot says so.

This is a port of [eng-knowledge-copilot](https://github.com/frankhou42/eng-knowledge-copilot), which runs on one computer. The question here: **on Databricks, does search by meaning or hybrid search beat plain word search (BM25) enough to justify it?** What counts as better was [fixed before the first run](eval/README.md#what-counts-as-better).

> **Status: built and tested without a workspace, not yet run on Databricks.** There are no results yet. The notebooks, the search index and the app haven't been tried in a real workspace.

The documents are 145 pages and 50 closed bug reports of [Zephyr](https://github.com/zephyrproject-rtos/zephyr), an open-source operating system for small devices ([source and licence](corpus/SOURCE.md)). This project isn't connected to Zephyr or Databricks.

## How it works

```
corpus/  ->  1,535 passages  ->  Delta table  ->  AI Search index (embeddings by Databricks)

question ->  five passages   ->  model: source, quote, answer
                             ->  code: is the quote in the passage?
                             ->  model: does the passage answer the question?
                             ->  an answer with its source, or "I don't know"
```

There are four ways to find the five passages. The model, the prompts and the checks are the same for all.

| Mode | Search |
|---|---|
| `bm25` | word search with SQLite, in memory; the baseline |
| `vector` | AI Search by meaning |
| `rrf` | `bm25` and `vector`, merged by reciprocal rank fusion |
| `native` | the hybrid search of AI Search |

If the search or the model fails, the outcome is "failed". It never turns into an answer or into "I don't know". Every question leaves a trace in MLflow with the passages, both model calls and the outcome. A vote in the app is saved on that trace.

## Run it without Databricks

You need [uv](https://docs.astral.sh/uv/) and Node 22. The browser tests use your installed Chrome.

```sh
make test   # 92 Python tests, with stand-ins for the search index and the model
make e2e    # 8 browser tests
make demo   # the original with local models; needs Ollama
```

## Run it on Databricks

A free account ([Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition)) is meant to be enough. Sign in once, then start the notebooks from your computer. Each one runs as a job that takes the code from GitHub at one commit.

```sh
export DATABRICKS_HOST=https://<your workspace>.cloud.databricks.com
uv run python scripts/workspace.py login            # opens the browser
uv run python scripts/workspace.py run 00_check     # which models are there?
uv run python scripts/workspace.py run 01_load      # the Delta table
uv run python scripts/workspace.py run 02_index     # the search index
uv run python scripts/workspace.py run 03_smoke     # five questions in all modes
uv run python scripts/workspace.py run 05_live_tests
```

The comparison, and the results table from its raw answers:

```sh
uv run python scripts/workspace.py run 04_evaluate split=dev
uv run python scripts/workspace.py run 04_evaluate split=heldout --ref frozen-v1
uv run python scripts/workspace.py run 04_evaluate split=own_words --ref frozen-v1
uv run python scripts/workspace.py fetch heldout-<commit> results
uv run python scripts/workspace.py fetch own_words-<commit> results/own_words
make table
```

If the daily quota runs out, start `04_evaluate` again with the same settings. It asks only what is missing. You can also open the repository as a Git folder and run the notebooks by hand, but the held-out questions only run as a job, because only then is the commit certain.

The app needs the built page, which is only on the branch `deploy`:

```sh
make deploy-branch && git push origin deploy
uv run python scripts/workspace.py deploy
```

## Limits

- **Each question set leans one way.** The 48 held-out questions mostly use the words of the documents, which suits BM25. The 48 [own-words questions](eval/README.md#a-second-set-in-peoples-own-words) avoid them, which suits a search by meaning. So they are reported apart.
- **The held-out questions are reused.** The local version already ran them once. Old and new scores can't be compared as a gain from the search, because the models changed too. [More](eval/README.md#on-databricks)
- **No person has checked the questions.** A coding agent wrote them and the patterns that grade the answers. `scripts/label.py` is for the first check by a person.
- Each question is answered alone, without the ones before it.

## Who wrote it

A coding agent (Claude Code) wrote the code, the questions, the tests and this README. The owner of the repository wrote no code. The documents are Zephyr's.
