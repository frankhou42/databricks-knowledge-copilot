# Evaluation questions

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
