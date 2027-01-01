# Engineering Knowledge Copilot on Databricks

Ask a question about an engineering project's documentation. The answer comes with the sentence it is based on and a link to the page. If the documents don't say it, the copilot says so.

This is a port of [eng-knowledge-copilot](https://github.com/frankhou42/eng-knowledge-copilot), which runs on one computer. The question here: **on Databricks, does search by meaning or hybrid search beat plain word search (BM25) enough to justify it?** What counts as better was [fixed before the first run](eval/README.md#what-counts-as-better).

**Yes, if people don't use the words of the documents. Otherwise, no.** Both hybrid searches pass the rule. Search by meaning alone doesn't.

| Right passage in the top 5, of 36 | BM25 | Vector | BM25 and vector | AI Search hybrid |
|---|---:|---:|---:|---:|
| Questions in the words of the documents | 33 | 30 | 33 | **34** |
| Questions in people's own words | 9 | 18 | **23** | 17 |

Even the best search still misses 13 of the 36 own-words questions, and then the answer is often wrong. [All results](#results)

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

If the search or the model fails, the outcome is "failed". It never turns into an answer or into "I don't know". In the app, the word search steps in when AI Search is down. Every question leaves a trace in MLflow with the passages, both model calls and the outcome. A vote in the app is saved on that trace.

## Results

Run once, on January 1, 2027, on Databricks Free Edition, from the commit [`frozen-v1`](https://github.com/frankhou42/databricks-knowledge-copilot/tree/frozen-v1). Each set has 48 questions: 36 with an answer in the documents, 12 without.

| | BM25 | Vector | BM25 and vector | AI Search hybrid |
|---|---:|---:|---:|---:|
| **Held-out** (words of the documents) | | | | |
| Right answer with the right source, of 36 | 30 | 29 | 30 | 32 |
| Refused when there is no answer, of 12 | 12 | 11 | 12 | 12 |
| **Own words** | | | | |
| Right answer with the right source, of 36 | 9 | 16 | 20 | 14 |
| Refused when there is no answer, of 12 | 8 | 10 | 8 | 9 |
| Search time, median | 1 ms | 282 ms | 270 ms | 266 ms |

The rule looks at the own-words questions on which a mode and BM25 differ, and needs p below 0.017:

| | Passage found: only this mode / only BM25 | p | Right overall: only this mode / only BM25 | Beats BM25? |
|---|---:|---:|---:|---|
| Vector | 13 / 4 | 0.049 | 14 / 5 | no |
| BM25 and vector | 14 / 0 | <0.001 | 12 / 1 | **yes** |
| AI Search hybrid | 8 / 0 | 0.008 | 7 / 1 | **yes** |

- **Merging adds without taking away.** For "How lopsided can the sorted tree get in the worst case?", BM25 misses the passage and the search by meaning finds it. On other questions it is the other way round. Merged, no passage that BM25 found was lost.
- **Databricks loses to BM25 on the held-out questions when it searches by meaning alone:** 30 passages against 33, and the right passage is in first place 23 times against 29. The merged search is level with BM25 there. So for users who know the terms of the documents, BM25 is enough: same quality, no index to pay for, and no 270 ms per search.
- **The app uses the merged search.** It found more than AI Search hybrid (23 against 17), but that difference can be luck (7 / 1, p = 0.07; this comparison wasn't planned).
- **With own-words questions, no mode is reliable.** The merged search gave 35 answers, and 15 of them were wrong or not supported by the right page. It also answered 4 of the 12 questions that have no answer. For "How do I back up the stored settings to a server on the internet?" it answered with `settings_save()`, although the documents describe no such backup.
- **Every quote shown with an answer is real:** each is in its passage, word for word apart from formatting. But a real quote can still answer another question, which is how most wrong answers got through both checks.
- **The judge of MLflow** called 32 of the 44 wrong own-words answers supported. It only checks whether the passages support the answer, not whether that is the right answer. It changes no grade.
- **Waiting:** 64 of the 384 answers took more than 30 seconds, because the free account limits how often the model can be called. Without a wait, an answer takes about 2 seconds.

Everything is in `results/`: the [held-out table](results/table.md), the [own-words table](results/own_words/table.md), every question on which the modes differ ([held-out](results/differences.md), [own words](results/own_words/differences.md)) and the raw answers. `make table` builds the tables again from the raw answers.

One question in MLflow (W27, merged search), with the search and both model calls:

![A trace in MLflow with the spans ask, retrieve, model and model, the question, the answer, the five passages and the quote](docs/trace.png)

The final runs in MLflow. `right/mean` counts right answers and right refusals together:

![A table of evaluation runs in MLflow with groundedness, quote in passage and right for each mode](docs/runs.png)

**A local test came first**, with other embeddings on a laptop: BM25 found 9 of 36 own-words passages, vector 16 and merged 19 ([details](eval/README.md#a-second-set-in-peoples-own-words)). It showed that the held-out questions alone would have hidden the difference.

## Run it without Databricks

You need [uv](https://docs.astral.sh/uv/) and Node 22. The browser tests use your installed Chrome.

```sh
make test   # 131 Python tests; no model, no workspace
make e2e    # 8 browser tests
make demo   # the original with local models; needs Ollama
```

## Run it on Databricks

A free account ([Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition)) is enough. Building the index took about 40 minutes, and each of the two final runs about 40. Sign in once, then start the notebooks from your computer. Each one runs as a job that takes the code from GitHub at one commit.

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

![The app in Databricks: an answer with its quote and source and a saved vote, and below it a question that it refuses](docs/app.png)

The app in the workspace on January 1, 2027. The coding agent asked these two questions and gave the vote, to check that an answer, a refusal and a vote work. Both questions and the vote are on their traces in MLflow. People need a login for the workspace to open the app. Databricks stopped it by itself within a few hours; running `deploy` again starts it.

## Limits

- **Each question set leans one way.** The 48 held-out questions mostly use the words of the documents, which suits BM25. The 48 [own-words questions](eval/README.md#a-second-set-in-peoples-own-words) avoid them, which suits a search by meaning. So they are reported apart.
- **The held-out questions are reused.** The local version already ran them once. Old and new scores can't be compared as a gain from the search, because the models changed too. [More](eval/README.md#on-databricks)
- **No person has checked the questions or the grades.** A coding agent wrote them and the patterns that grade the answers. The patterns are rough. For W04, they accept "one shared task watchdog", although the page says that there are several channels. No grade was changed. `scripts/label.py` is for the first check by a person.
- **One run.** The model can answer a little differently the next time. The passages found don't depend on it.
- Each question is answered alone, without the ones before it.

## Who wrote it

A coding agent (Claude Code) wrote the code, the questions, the tests and this README. The owner of the repository wrote no code. They set the task, signed in to their workspace, approved one change to the answer prompt and gave the go for the final runs; the agent started them. The documents are Zephyr's.
