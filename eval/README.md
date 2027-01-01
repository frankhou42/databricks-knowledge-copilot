# Evaluation questions

This file has two parts: the questions and the choices of the original, local version, and [what changed for Databricks](#on-databricks).

68 questions about the corpus: 20 for development (5 without an answer) and 48 held out (12 without an answer). For each question with an answer there is the page, the exact words on that page that answer it, and a pattern that a correct answer has to match. So the grading needs no model.

The questions were written by a coding agent (Claude Code) from the pages, before the search and the answering code. A script checked that each quoted passage is on exactly one page. No person has checked them. The held-out questions were not used while the prompts and the search were adjusted.

The pattern is a rough check: it accepts an answer that contains the key fact and also something wrong.

## Choices made before the held-out run

Prompts, checks and search were changed only on the 20 development questions, in four rounds. The last round, and reranking from the round before it:

| | BM25 | Hybrid | Hybrid and model reranking |
|---|---:|---:|---:|
| Right passage in the top 5 | 14 of 15 | 14 of 15 | 14 of 15 |
| Right answer with the right source | 13 of 15 | 13 of 15 | 13 of 15 |
| Refused when there is no answer | 5 of 5 | 4 of 5 | 4 of 5 |
| Whole answer, median | 9.0 s | 9.3 s | 16.2 s |

- **Reranking is out.** It costs about 6 seconds a question and found nothing more. The code stays, as `--how rerank`.
- **Hybrid is the app's search and goes into the held-out run against BM25.** The development questions don't show that it is better: BM25 is level, and one ahead on refusals. The reason to keep it is that people ask in other words than the documents use, and most of these questions were written from the pages. The held-out run tests whether that reason holds.
- Both searches use the same prompts, checks and model, so the comparison is about the search alone.
- One development answer (D10) counts as unsupported although it is right: another page says the same thing. The grading stays as it is.

## On Databricks

**The held-out questions are reused.** The local version already ran them once ([its answers](original/)). Nobody changed anything after that because of them, but they are no longer new. Old and new scores can't be compared as a gain from the search, because the models changed too.

Fixed before the first run in the workspace:

- Four modes: `bm25`, `vector`, `rrf` (BM25 and vector, with the original fusion) and `native` (the hybrid search of AI Search). Same model, prompts and checks for all.
- `bm25` is the baseline.
- Grading by the original rules, in code. The judge of MLflow is reported next to it and changes no grade.
- A failure of the workspace, such as a used-up quota, is asked again. An answer that isn't valid JSON is the model's fault and counts as a failure.

### A second set, in people's own words

The 48 held-out questions can't show whether another search is better:

- BM25 finds the right passage for 33 of the 36 that have an answer. Another search can win at most 3 questions, and even 3 wins without a loss could easily be luck (sign test, p = 0.25).
- Most of them use the words of the page. In the median question, 68% of the content words are also in the right passage. That suits a word search.

[`own_words.jsonl`](own_words.jsonl) has 48 more: 36 with an answer, 12 without. They ask the way somebody would who hasn't read the page: "a counting lock that is already full" instead of "semaphore at its limit". Here, 27% of the content words are in the right passage.

- [`scripts/draw_passages.py`](../scripts/draw_passages.py) drew one passage from each of 48 random pages that no older question uses. A coding agent wrote the questions from them and left out 12 passages without a clear fact.
- They were committed before any search ran on them. None was changed or dropped because of what a search found.
- **This set leans the other way.** Avoiding the words of the page suits a search by meaning. So both sets are reported, always apart, and never as one number.

**What is already known about both sets.** After that commit, [`scripts/local_search.py`](../scripts/local_search.py) searched once for each question, with BM25 and with local embeddings, to see whether the questions leave room for a difference. They do ([the rows](local_search.jsonl)):

| Questions | BM25 | Vector | Both merged | Only merged / only BM25 | p |
|---|---:|---:|---:|---:|---:|
| Held-out | 33 of 36 | 30 of 36 | 33 of 36 | 1 / 1 | 1.000 |
| Own words | 9 of 36 | 16 of 36 | 19 of 36 | 11 / 1 | 0.006 |

These embeddings are `nomic-embed-text`, on a laptop. If any passage of the right page counts, the own-words numbers are 18, 21 and 24. Nothing was changed because of it. No answer was written, and the search of Databricks hadn't seen the questions.

### What counts as better

Fixed before the first run in the workspace. A mode beats BM25 if it finds the right passage in the top 5 more often on the own-words questions, with p below 0.017 in the exact sign test (0.05 divided by three comparisons), and doesn't get fewer questions right overall on either set. With 36 questions that takes at least 7 wins and no loss, so only a large difference can show.

### Choices made on the development questions

Made on January 1, 2027, before the first held-out or own-words question was asked in the workspace.

- **Chat model: `databricks-gemma-3-12b`**, the first candidate. It gives valid JSON for the schema, so the second candidate (Llama 3.3 70B) wasn't compared.
- **`maxLength` is left out of the schemas.** Databricks refuses it.
- **One line was added to the answer prompt:** "Don't mention passage or source numbers in the answer." In the first run, 48 answers named a number that readers never see. In the second run, none did, and no right answer was lost. The owner of the repository approved this change.
- **More room for the output: 800 tokens** instead of 400 and 200. In the second run, one check copied a whole passage and was cut off.
- **Not changed:** the prompt of the second check. In the first run it accepted a wrong answer (D16, "Vdd volts"). One question is too little to change it.
- All four modes stay in the final runs. The second development run had 18 (BM25 and vector), 19 (merged) and 19 (native) of 20 questions right overall, which doesn't separate them.
- After the two changes, a third run with BM25 alone had 19 of 20 right.
- The app uses BM25 until the final runs are in. (They are: it now uses BM25 and vector, merged.)
