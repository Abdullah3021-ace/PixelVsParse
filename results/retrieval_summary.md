# Retrieval results (k = 5)

60 questions: 19 text, 25 table, 16 chart. A hit = a returned page that is one of the question's evidence pages (right doc + page). Doc hit@5 = a gold document is anywhere in the top 5.

Two settings, same indexes:
- **Open corpus**: every method searches all 13 PDFs (1,456 pages).
- **Company filter**: every method searches only the PDFs of the company the question is about, filtered before ranking. For AES, J&J and Verizon that is the Q4 2022 deck + the 2022 10-K (16 chart + 9 FinanceBench questions); for the other 7 companies it is their one filing (35 FinanceBench questions), so doc hit@5 is trivially 100% for those.

## Headline: both settings

| Method | open hit@1 | open hit@5 | company hit@1 | company hit@5 |
|---|---:|---:|---:|---:|
| A: text RAG | 37% | 57% | 40% | 62% |
| B: detect + summarize | 30% | 67% | 32% | 68% |
| C1: PixelRAG (base) | 25% | 52% | 32% | 63% |
| C2: PixelRAG + paper LoRA | 27% | 55% | 33% | 72% |
| D: ColQwen2.5 | 38% | 62% | 48% | 68% |
| E: hybrid, RRF of B + C2 | 33% | 62% | 35% | 72% |

## Open corpus (all 13 PDFs)

### Overall

| Method | hit@1 | hit@5 | doc hit@5 | avg query | top page from another company |
|---|---:|---:|---:|---:|---:|
| A: text RAG | 37% | 57% | 92% | 47 ms | 7 of 60 |
| B: detect + summarize | 30% | 67% | 97% | 47 ms | 5 of 60 |
| C1: PixelRAG (base) | 25% | 52% | 88% | 71 ms | 12 of 60 |
| C2: PixelRAG + paper LoRA | 27% | 55% | 85% | 72 ms | 14 of 60 |
| D: ColQwen2.5 | 38% | 62% | 88% | 154 ms | 14 of 60 |
| E: hybrid, RRF of B + C2 | 33% | 62% | 93% | 119 ms | 7 of 60 |

### By question type

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 | text doc@5 | table doc@5 | chart doc@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: text RAG | 26% | 42% | 44% | 68% | 38% | 56% | 95% | 92% | 88% |
| B: detect + summarize | 26% | 53% | 32% | 80% | 31% | 62% | 95% | 96% | 100% |
| C1: PixelRAG (base) | 5% | 32% | 16% | 44% | 62% | 88% | 89% | 80% | 100% |
| C2: PixelRAG + paper LoRA | 5% | 26% | 20% | 48% | 62% | 100% | 79% | 80% | 100% |
| D: ColQwen2.5 | 21% | 58% | 20% | 40% | 88% | 100% | 95% | 76% | 100% |
| E: hybrid, RRF of B + C2 | 11% | 37% | 40% | 64% | 50% | 88% | 89% | 92% | 100% |

## Company filter (only the question's company's PDFs)

### Overall

| Method | hit@1 | hit@5 | doc hit@5 | avg query |
|---|---:|---:|---:|---:|
| A: text RAG | 40% | 62% | 97% | 47 ms |
| B: detect + summarize | 32% | 68% | 100% | 48 ms |
| C1: PixelRAG (base) | 32% | 63% | 98% | 71 ms |
| C2: PixelRAG + paper LoRA | 33% | 72% | 98% | 72 ms |
| D: ColQwen2.5 | 48% | 68% | 97% | 112 ms |
| E: hybrid, RRF of B + C2 | 35% | 72% | 100% | 120 ms |

### By question type

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 | text doc@5 | table doc@5 | chart doc@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: text RAG | 37% | 53% | 44% | 72% | 38% | 56% | 100% | 100% | 88% |
| B: detect + summarize | 32% | 58% | 32% | 80% | 31% | 62% | 100% | 100% | 100% |
| C1: PixelRAG (base) | 16% | 47% | 24% | 60% | 62% | 88% | 100% | 96% | 100% |
| C2: PixelRAG + paper LoRA | 11% | 53% | 32% | 68% | 62% | 100% | 100% | 96% | 100% |
| D: ColQwen2.5 | 32% | 68% | 36% | 48% | 88% | 100% | 95% | 96% | 100% |
| E: hybrid, RRF of B + C2 | 16% | 53% | 40% | 76% | 50% | 88% | 100% | 100% | 100% |

## Cost (same for both settings)

| Method | build time | index size | + stored images/model | API cost |
|---|---:|---:|---:|---:|
| A: text RAG | 16.0 min | 19.8 MB | – | $0.00 |
| B: detect + summarize | 140.7 min | 25.7 MB | 166.8 MB (table/figure crops) | $0.44 |
| C1: PixelRAG (base) | 49.0 min | 5.8 MB | 722.0 MB (200-dpi page JPEGs + 12 MB upstream FAISS file, unused by numpy search) | $0.00 |
| C2: PixelRAG + paper LoRA | 45.3 min | 5.7 MB | 4.0 GB (merged LoRA model copy (page JPEGs shared with C1)) | $0.00 |
| D: ColQwen2.5 | 129.9 min | 268.0 MB | – | $0.00 |
| E: hybrid, RRF of B + C2 | – | 31.4 MB | – | $0.00 |

Index size = what search needs (vectors, chunk text, metadata). The next column is what is stored besides that so the method can return an image (page renders or crops) or, for C2, the merged model.
Build time excludes one-off model downloads. Avg query = encode the question + search, model already loaded.
B's build time = A's build + layout detection (47 min on CPU while C1's build was using the machine; ~0.5 s/page, about 12 min, when run alone) + summarizing (Claude API calls, one at a time) + embedding the summaries (on MPS while D's build was also running, so slower than alone). C2's = merging the adapter + embedding (it reuses C1's page renders). D's = embedding time across both runs (run 2 + run 2b), excluding model load; about 34 min of it is one 64-page part that ran ~9x slower while B's summary embedding shared the GPU (see build_stats.json). E has no build or index of its own: it fuses B's and C2's rankings, so it needs both of their indexes (size shown = B + C2) and its query time is B's + C2's.
