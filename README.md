# Engineering Knowledge Copilot

Ask a question about an engineering project's documentation. The answer comes with the sentence it is based on and a link to the page. If the documents don't say it, the copilot says so.

The documents are 145 pages and 50 closed bug reports of [Zephyr](https://github.com/zephyrproject-rtos/zephyr), an open-source operating system for small devices ([source and licence](corpus/SOURCE.md)). This project isn't connected to Zephyr.

![The chat page: a question, the answer, and the quoted sentence with a link to its page](docs/chat.png)

**Main result:** on 48 held-out questions, searching by words and meaning together was no better than plain word search (BM25). Both found the right passage for 33 of 36. The combined search gave 29 right answers against 27, but answered 3 of 12 questions that the documents don't answer. BM25 refused all 12. [Details](#results)

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node 22. The demo and the comparison also need [Ollama](https://ollama.com) with two local models:

```sh
ollama pull gemma3:4b && ollama pull nomic-embed-text

make demo      # http://127.0.0.1:8050; the first start reads the corpus, about a minute
make test      # 45 Python tests; no model needed
make e2e       # 8 browser tests with a stand-in for the model
make compare   # the comparison, about 12 min
```

The browser tests use your installed Chrome.

## How it works

1. **Cut.** Every page is cut into passages of about 170 words, never across a heading. Empty and unreadable files are skipped and listed on the page "What to fix".
2. **Search.** Two searches run for each question: by words (BM25, SQLite) and by meaning (embeddings). Reciprocal rank fusion merges them, and the best five passages go to the model.
3. **Answer.** The model picks a sentence first and then answers from it. Code checks that the passage was among the five and that the quote is really in it.
4. **Check.** A second, short question to the model asks whether the passage gives what the question wants. If any step fails, the answer is "I don't know". A question with a name that no document has, such as another product, gets that answer at once.
5. **Learn.** Every question is stored with its outcome, reason, time and tokens. People can vote and leave a note. The page "What to fix" lists the pages behind bad answers, questions without an answer, and why answers were refused.

A model that doesn't respond is reported as that, not as "I don't know". Without the embedding model, the search by words works alone, and the page says so.

## Results

48 held-out questions, 12 of them without an answer in the documents. Both searches use the same model (`gemma3:4b`, local, temperature 0), prompts and checks. One run, from a clean commit.

| | BM25 | Words and meaning |
|---|---:|---:|
| Right passage in the top 5 | 33 of 36 | 33 of 36 |
| Right answer with the right source | 27 of 36 | **29 of 36** |
| Answers that are right and supported | **27 of 30** | 29 of 34 |
| Refused when there is no answer | **12 of 12** | 9 of 12 |
| Failure: wrong | 3 | 2 |
| Failure: unsupported | **0** | 3 |
| Failure: missing | 6 | 5 |
| Search time, median | **1 ms** | 114 ms |
| Whole answer, median | 7.8 s | 7.6 s |

Counting right answers and right refusals together, it is 39 against 38 of 48. They differ on 11 questions, 6 one way and 5 the other, which is no evidence for either. **BM25 would be the simpler choice**: it needs no second model and never answered without support here. The app still uses the combined search, because I fixed that [before the held-out run](eval/README.md#choices-made-before-the-held-out-run). To switch, change `HOW` in `src/copilot/api.py`.

I also tried letting the model rerank the passages. On the development questions it cost about 6 seconds more and gave no more right answers, so it was left out.

What I saw when reading all 96 answers:

- **The quote check proves that a sentence exists, not that it answers the question.** Asked how many amperes a power domain can switch, the copilot said 1.5, with a true quote about USB charging.
- **The second look is weak.** It stopped 9 bad answers, but let all 8 wrong or unsupported ones pass and refused 4 right ones. The same small model writes the answer and checks it.
- **6 of the 11 missing answers were right and got refused**: 4 by the second look, 1 because the model put two lines into one quote, 1 because the model gave the right answer but no source.
- **The grading was too kind once.** H10 with the combined search counts as right but turns the reason around. No answer that counts as wrong or unsupported was right. I didn't change any grade.

The raw answers are in [`results/raw.jsonl`](results/raw.jsonl), the model versions and the commit in [`results/manifest.json`](results/manifest.json). `make compare OUT=out/again` repeats the run without overwriting them.

## Tests

The Python tests cover a known question with its source, unanswerable questions, broken and empty documents, a model that never answers, citations of passages that weren't retrieved, invented quotes, votes, and the grading itself. The browser tests run the real page, also at 320 pixels wide, with the keyboard focus and contrast rules of axe.

I also broke the code on purpose in 27 ways. The tests first missed 8 of them, mostly in the grading. They now catch all.

## Limits

- **The questions weren't checked by a person.** A coding agent wrote them from the pages, before the search existed. Each one names one page as the source, although another page may say the same.
- **The grading is a pattern.** It looks for the key fact in the answer, and can't see a mistake next to it.
- **Nobody else has used it yet.** Two or three people should try it with their own questions. What they change belongs here.
- Each question is answered alone, without the ones before it. There are no accounts; the server only listens on 127.0.0.1.

## Who wrote it

A coding agent (Claude Code) wrote the code, the questions, the tests and this README. The documents are Zephyr's.
