| | BM25 | Vector | BM25 and vector | AI Search hybrid |
|---|---:|---:|---:|---:|
| Right passage in the top 5 | 33 of 36 (92%) | 30 of 36 (83%) | 33 of 36 (92%) | 34 of 36 (94%) |
| Right answer with the right source | 30 of 36 (83%) | 29 of 36 (81%) | 30 of 36 (83%) | 32 of 36 (89%) |
| Answers that are right and supported | 30 of 35 (86%) | 29 of 35 (83%) | 30 of 33 (91%) | 32 of 35 (91%) |
| Refused when there is no answer | 12 of 12 (100%) | 11 of 12 (92%) | 12 of 12 (100%) | 12 of 12 (100%) |
| Failure: wrong | 5 | 4 | 3 | 3 |
| Failure: unsupported | 0 | 2 | 0 | 0 |
| Failure: missing | 1 | 2 | 3 | 1 |
| Failure: no model answer | 0 | 0 | 0 | 0 |
| Search time, median | 1 ms | 269 ms | 257 ms | 297 ms |
| Whole answer, median | 1.6 s | 2.0 s | 1.9 s | 1.9 s |
| Tokens per question | 1,707 | 1,778 | 1,693 | 1,757 |

Against BM25, on the same questions:

| | Right passage found: only here / only BM25 | p | Right overall: only here / only BM25 | p |
|---|---:|---:|---:|---:|
| Vector | 2 / 5 | 0.453 | 4 / 6 | 0.754 |
| BM25 and vector | 2 / 2 | 1.000 | 3 / 3 | 1.000 |
| AI Search hybrid | 2 / 1 | 1.000 | 3 / 1 | 0.625 |

Right passage in first place, of 36: BM25 29, Vector 23, BM25 and vector 25, AI Search hybrid 26.
