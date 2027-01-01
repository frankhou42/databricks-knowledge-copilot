| | BM25 | Vector | BM25 and vector | AI Search hybrid |
|---|---:|---:|---:|---:|
| Right passage in the top 5 | 9 of 36 (25%) | 18 of 36 (50%) | 23 of 36 (64%) | 17 of 36 (47%) |
| Right answer with the right source | 9 of 36 (25%) | 16 of 36 (44%) | 20 of 36 (56%) | 14 of 36 (39%) |
| Answers that are right and supported | 9 of 27 (33%) | 16 of 29 (55%) | 20 of 35 (57%) | 14 of 29 (48%) |
| Refused when there is no answer | 8 of 12 (67%) | 10 of 12 (83%) | 8 of 12 (67%) | 9 of 12 (75%) |
| Failure: wrong | 14 | 10 | 10 | 10 |
| Failure: unsupported | 4 | 3 | 5 | 5 |
| Failure: missing | 12 | 9 | 5 | 10 |
| Failure: no model answer | 1 | 0 | 0 | 0 |
| Search time, median | 1 ms | 282 ms | 270 ms | 266 ms |
| Whole answer, median | 1.9 s | 2.0 s | 2.4 s | 2.0 s |
| Tokens per question | 1,888 | 1,828 | 1,974 | 1,933 |

Against BM25, on the same questions:

| | Right passage found: only here / only BM25 | p | Right overall: only here / only BM25 | p |
|---|---:|---:|---:|---:|
| Vector | 13 / 4 | 0.049 | 14 / 5 | 0.064 |
| BM25 and vector | 14 / 0 | <0.001 | 12 / 1 | 0.003 |
| AI Search hybrid | 8 / 0 | 0.008 | 7 / 1 | 0.070 |

Right passage in first place, of 36: BM25 2, Vector 8, BM25 and vector 5, AI Search hybrid 8.
