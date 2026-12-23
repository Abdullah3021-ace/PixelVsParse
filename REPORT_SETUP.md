# REPORT_SETUP: pixel_vs_parse setup (Steps 0 to 5)

## 1. Summary

**Passed**
- Environment: Apple M5, Python 3.12 venv (uv), poppler installed, `pixelrag` 0.4.0 installed.
- PixelRAG smoke test: **PASS**. The README query returned **page 2** (score 0.623). The index was built on **MPS** in 57 s: 35 pages became 35 tiles and 35 vectors. Getting there took four workarounds (see "Failed" below and section 9).
- Page mapping: the page is **`tile_index + 1`** and the file is **`url`**. There is no explicit page field, but the mapping is exact for PDFs (section 3.5).
- FinanceBench subset: 10 docs from 10 companies in 8 GICS sectors, **44 questions**, 1,358 pages.
- Page convention: FinanceBench `evidence_page_num` is **0-indexed**. **52/52** evidence items (all 44 questions) matched physical page `n+1`, with 0 mismatches. Our file stores 1-indexed pages.
- Chart questions: 3 official IR decks (Verizon, AES, J&J; Q4 2022), **16 chart questions**, page PNGs in `data/chart_pages/`.
- `data/questions.json`: **60 questions** (25 table, 19 text, 16 chart). 21 are flagged `needs_human_check`.
- Skeleton, README, .gitignore, `git init` and one commit with no AI attribution. Nothing pushed.

**Failed / needed workarounds**
- The README example "index a PDF and search it locally" **does not run as written** on this setup. It fails in three places: a single-file `source.path` indexes 0 docs, `[index]` lacks the serve dependencies, and the serve command can't find `articles.json`.
- `pixelrag serve` **crashes on this Mac** because torch and faiss each load their own OpenMP runtime: first a segfault at model load, then `OMP Error #15` on the first search. It works with a wrapper script plus `KMP_DUPLICATE_LIB_OK=TRUE`, and the rankings were verified identical against a faiss-free recomputation.
- My mistake: a `git ls-tree -l` in the blob-less FinanceBench clone pulled about 241 of the 368 FinanceBench PDFs (422 MB) into `scratch/financebench_repo/repo/.git` before I killed it. Nothing was checked out and `scratch/` is gitignored.

**Decisions for you**
1. **Chart questions and the text layer.** All 14 chart pages are vector charts, so their data labels (for example "$27.6") **are in the PDF text layer**. A text extractor sees the numbers but not which bar, slice or legend entry they belong to (e.g., Verizon p3 extracts as `$34.1 $35.3 $26.7 $27.6 4Q 2021 4Q 2022 ...`). The chart questions therefore test whether a method keeps chart structure, not whether it can see pixel-only numbers. Is that the "chart" category you want? If you want image-only charts, a different deck source would be needed.
2. **How Method C serves results.** You can keep PixelRAG's server with the "unsafe" `KMP_DUPLICATE_LIB_OK` flag, or search PixelRAG's embeddings in-process with numpy. The corpus is about 1.5k vectors, and on the smoke test numpy gave identical top-5 pages and scores. I recommend in-process.
3. **Base model vs LoRA adapter for Method C.** `pixelrag index build` uses the base `Qwen/Qwen3-VL-Embedding-2B`. The paper's tuned adapter (`Chrisyichuan/wiki-screenshot-embedding-lora`) was trained on web screenshots and can be loaded with `serve --peft-adapter`, but the build does not apply it to the index side.
4. **Hand checks.** Verify the 16 chart questions and the 5 flagged FinanceBench tags (section 6).
5. **Disk cleanup.** `scratch/financebench_repo/` (428 MB, mostly the accidental blobs) can be deleted. `data/pdfs/` and `data/scripts/` do not need it.

## 2. Environment

| Item | Value |
|---|---|
| Machine | Apple **M5** (arm64), 10 cores, 16 GB RAM |
| OS | macOS 27.0 (build 26A428) |
| Python | **3.12.14** (uv 0.12.19, `.venv/`). 3.11 was not possible because pixelrag needs ≥3.12 |
| pixelrag | **0.4.0** (`pixelrag[index,pdf,serve]`) |
| torch / transformers / faiss-cpu | 2.16.0 / 5.27.1 / 1.16.1 |
| PyMuPDF / numpy | 2.3 / 2.5.5 |
| poppler | 26.12.0 (Homebrew; `pdftoppm` was missing and is now installed) |
| Device used | **Index build: `mps`** (fp16, log line `Model loaded on mps`). **Query encoding in `pixelrag serve`: `cpu`** (fp32); serve only accepts `--device cpu|cuda` |

## 3. Smoke test

### 3.1 Commands run (in `scratch/smoke_test/`)
```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python 'pixelrag[index,pdf]'
curl -L -o paper.pdf https://raw.githubusercontent.com/StarTrail-org/PixelRAG/main/assets/pixelrag-paper.pdf   # 35 pages
# pixelrag.yaml exactly as README (path: ./paper.pdf, model Qwen/Qwen3-VL-Embedding-2B, device auto, output ./paper_index)
pixelrag index build                          # attempt 1 FAILED: "Rendering 0 documents" -> FAISS "No shard files found!" (exit 1)
# fix: put the PDF in a folder, set source.path: ./docs (config otherwise identical)
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3-VL-Embedding-2B')"  # pre-download, kept out of build timing
pixelrag index build                          # attempt 2 OK (57 s)
uv pip install --python .venv/bin/python 'pixelrag[index,pdf,serve]'   # fastapi/uvicorn missing from [index,pdf]
pixelrag serve --index-dir ./paper_index --port 30001   # README exact: FAILED, FileNotFoundError './articles.json'
pixelrag serve --index-dir ./paper_index --articles-json ./paper_index/articles.json --tiles-dir ./paper_index/tiles --port 30001
                                              # FAILED: segfault while loading model (faiss imported before torch)
KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 python serve_wrapper.py --index-dir ./paper_index \
    --articles-json ./paper_index/articles.json --tiles-dir ./paper_index/tiles --port 30001   # OK
curl -X POST http://localhost:30001/search -H "Content-Type: application/json" \
  -d '{"queries": [{"text": "Overview of PixelRAG and the diagram"}], "n_docs": 1}'
# server stopped afterwards (kill <pid>; port 30001 confirmed closed)
```
`serve_wrapper.py` (in `scratch/smoke_test/`) imports torch before faiss, attaches the upstream request-id log filter to the root handlers, and then calls `pixelrag_serve.api.main()`. The installed package is not modified.

### 3.2 Result
**PASS.** The top hit is `tile_index: 1`, which is **page 2** (Figure 1, "Overview of PIXELRAG"). I checked by viewing the tile image. With `n_docs: 5` the order is pages 2, 3, 4, 1, 11 (scores 0.623, 0.561, 0.537, 0.509, 0.473). Re-encoding the query in a separate process without faiss and ranking with numpy gave **identical pages and scores**, so the duplicate-OpenMP workaround is not corrupting results. `include_images: true` returns the JPEG as base64, and `GET /tile/0/1/0` serves it.

### 3.3 Timings (model already cached)
| Stage | Time |
|---|---|
| Render (pdf2image, 200 dpi) | 2.4 s for 35 pages (0.067 s/page) |
| Chunk | ~0.1 s (skipped; PDFs are pre-chunked) |
| Embed stage: Python imports | 9.4 s |
| Embed stage: model load to MPS | 5.6 s |
| Embed stage: embedding | **38.5 s for 35 pages = 1.10 s/page (54.6 pages/min)** |
| FAISS build | 0.1 s |
| **Total wall-clock** | **56.5 s → 37.1 pages/min end to end** |

- Pages: 35. Tiles: 35. Vectors: 35 (dimension 2048, IVF with nlist=1; index is 295 KB).
- Serve: the first query took 6.8 s to encode on CPU (cold); the next query took 0.58 s.
- One-time model download: about 4 GB from the Hugging Face Hub, before the build.

### 3.4 Raw search JSON (README query, `n_docs: 1`), saved at `scratch/smoke_test/search_response_n1.json`
```json
{
    "results": [
        {
            "hits": [
                {
                    "score": 0.6233987212181091,
                    "vector_id": 1,
                    "article_id": 0,
                    "tile_index": 1,
                    "chunk_index": 0,
                    "y_offset": 0,
                    "tile_height": 2200,
                    "path": "0.png.tiles/tile_0001.jpg",
                    "url": "docs/paper.pdf",
                    "article_pages": null,
                    "image_base64": null
                }
            ]
        }
    ]
}
```

### 3.5 How a hit maps back to file and page
- **Page: `tile_index + 1`.** No response field is called "page", but for PDF sources `tile_index` is the 0-based page index:
  - `pixelrag_render/backends/pdf.py` calls `convert_from_path` for all pages in order. For each `idx, img in enumerate(images)` it writes `tile_{idx:04d}.jpg` and a chunk entry with `tile_index: idx, chunk_index: 0`.
  - `pixelrag_embed/embed_cpu.py` copies `tile_index` into the shard.
  - `pixelrag_embed/index.py` writes it to `metadata.npz["tile_indices"]`.
  - `pixelrag_serve/api.py` returns `tile_indices[vector_id]`.
  - Verified: `tile_index 1` is `tile_0001.jpg`, which is printed page 2.
- **File: `url`.** `url` is `articles.json[article_id]["url"]`, which is the PDF path as `LocalSource` found it, relative to the folder the build ran in (here `docs/paper.pdf`). `path` (`0.png.tiles/tile_0001.jpg`) carries the same information: the folder name is the `article_id` and the file number is the 0-based page.
- **What is in `metadata.npz`:** `article_ids`, `tile_indices`, `chunk_indices`, `y_offsets`, `tile_heights`. There is no filename or page field.
- **What is in `articles.json`:** a list indexed by `article_id`, e.g. `[{"title": "paper", "url": "docs/paper.pdf", "department": ""}]`.
- **Caveats for the benchmark:**
  1. `article_id` is a position in the sorted file list, so it changes if PDFs are added or removed. Key results on `basename(url)`, not `article_id`.
  2. `tile_index` means "page" only for PDFs. For web or HTML sources it is a vertical screenshot tile.
  3. `article_pages` is always null for PDFs (it only matches `chunk_*` files).
- **What we'd add:** nothing in PixelRAG itself. Method C only needs an adapter: `doc = basename(hit.url)`, `page = hit.tile_index + 1`.

**Tile size:** 1 PDF page = **1 tile = 1 chunk = 1 vector**. Tiles are rendered at 200 dpi as JPEG (quality 85): **1700×2200 px** for US Letter, 1700×2800 for legal size (Amcor 10-K), and about 2200×1700 for landscape slides. Before embedding, `embed_cpu` shrinks each image to at most 875 px wide, aligned to 28 px. A Letter page is therefore embedded at about **868×1120**, before any further resizing by the Qwen processor. Small table text in 10-Ks is heavily downsampled at this size, which could matter for Method C.

## 4. FinanceBench subset

**Source structure (inspected, not assumed):**
- `data/financebench_open_source.jsonl` has 150 questions across 84 documents. Its fields are `financebench_id, company, doc_name, question_type, question_reasoning, domain_question_num, question, answer, justification, dataset_subset_label, evidence[]`.
- Each `evidence[]` item has `evidence_text, doc_name, evidence_page_num, evidence_text_full_page`.
- `data/financebench_document_information.jsonl` has 361 rows with fields `doc_name, company, gics_sector, doc_type, doc_period, doc_link`.
- The README's field names differ from the data: it says `evidence_doc_name` and `comany_sector_gics`. All 150 questions use one document each; 35 have more than one evidence item.

Only 9 documents have 4 or more questions (maximum 7). So I took the top 6 by count, then added 3-question documents that bring in new sectors.

| File | Company | Sector (GICS) | Type | Pages | Questions |
|---|---|---|---|---:|---:|
| AMD_2022_10K.pdf | AMD | Information Technology | 10k | 121 | 7 |
| AMERICANEXPRESS_2022_10K.pdf | American Express | Financials | 10k | 260 | 7 |
| BOEING_2022_10K.pdf | Boeing | Industrials | 10k | 190 | 7 |
| AMCOR_2023_10K.pdf | Amcor | Materials | 10k | 156 | 4 |
| ULTABEAUTY_2023Q4_EARNINGS.pdf | Ulta Beauty | Consumer Discretionary | Earnings | 9 | 4 |
| AES_2022_10K.pdf | AES Corporation | Utilities | 10k | 257 | 3 |
| BESTBUY_2023_10K.pdf | Best Buy | Consumer Discretionary | 10k | 75 | 3 |
| JOHNSON_JOHNSON_2022_10K.pdf | Johnson & Johnson | Health Care | 10k | 151 | 3 |
| MGMRESORTS_2022Q4_EARNINGS.pdf | MGM Resorts | Consumer Discretionary | Earnings | 15 | 3 |
| VERIZON_2022_10K.pdf | Verizon | Communication Services | 10k | 124 | 3 |
| **Total (10 docs)** | | | | **1,358** | **44** |

The chart decks add 98 pages (Verizon 9, AES 49, J&J 40), so the whole corpus is **13 PDFs and 1,456 pages**. `data/pdf_sources.json` lists the URL, sha256 and page count for each file.

**Estimated PixelRAG indexing time (M5, MPS, based on the smoke test):**
| Corpus | Per-stage model (≈16 s fixed + 1.17 s/page) | Naive end-to-end rate (37.1 pages/min) |
|---|---|---|
| 10 FinanceBench docs (1,358 pages) | **~27 min** | ~37 min |
| All 13 PDFs (1,456 pages) | **~29 min** | ~39 min |

I'd plan on **about 30 minutes**. The per-stage model is the better estimate, because the smoke run's fixed overhead (imports and model load) is a large share of 35 pages. Caveats: this extrapolates from one 35-page run. Amcor's legal-size pages are about 27% taller, which means more vision tokens. Slides are smaller. The embedder runs with batch size 1 and keeps everything in one process; 16 GB RAM is fine for the 2B fp16 model.

## 5. Page number check

- **Convention found: FinanceBench `evidence_page_num` is 0-indexed** (as its README says). The physical PDF page is `evidence_page_num + 1`.
- **Method:** for each evidence item, PyMuPDF extracted text from physical pages p-1, p, p+1 and p+2 (1-indexed). Each page was scored by word 8-gram overlap with `evidence_text`. Script: `data/scripts/financebench_subset.py`; per-item scores: `data/page_check.json`.
- **Result: 52 of 52 evidence items (44 of 44 questions) matched best at offset +1.** The overlap at +1 was at least 0.92 (median 1.00). Read as 1-indexed (offset 0), the best overlap was 0.07.
- **Mismatches: none.**
- `data/questions.json` stores every page 1-indexed.

## 6. Question counts

| | text | table | chart | total |
|---|---:|---:|---:|---:|
| financebench | 19 | 25 | 0 | 44 |
| custom_chart | 0 | 0 | 16 | 16 |
| **total** | **19** | **25** | **16** | **60** |

`needs_human_check: true` is set on all 16 chart questions and on 5 FinanceBench questions:
- `fb_00476` (Amex p1): the answer comes from the small securities table on the cover page; borderline table/text.
- `fb_00723`, `fb_00720` (Amex p96): judgement answers ("not a useful metric") that depend on the income statement's structure.
- `fb_00956` (J&J p28): 1.3% appears both in a sentence and in a table on the same page.
- `fb_00669` (J&J p34): the drivers are in bullets, but the page is mostly charts.

None of the FinanceBench questions in the subset is a chart question. This matches the expectation that 10-Ks have few charts.

## 7. Chart questions

The decks are the official Q4 2022 decks of three companies already in the subset (FY2022, the same period as their 10-Ks). Page PNGs (150 dpi) are in `data/chart_pages/<DOC>_p<page>.png`. Every question has `needs_human_check: true`.

| id | doc | page | question | answer |
|---|---|---:|---|---|
| chart_01 | VERIZON_2022Q4_PRESENTATION.pdf | 3 | According to Verizon's 4Q 2022 earnings presentation, how much of Verizon's 4Q 2022 total revenue came from 'Service & other' (in $ billions)? | $27.6 billion |
| chart_02 | VERIZON_2022Q4_PRESENTATION.pdf | 3 | According to Verizon's 4Q 2022 earnings presentation, what was Verizon's Total Wireless service revenue for full-year 2021 (in $ billions)? | $68.5 billion |
| chart_03 | AES_2022Q4_PRESENTATION.pdf | 5 | In AES's fourth quarter and full year 2022 financial review, what percentage of AES's 12.2 GW backlog under long-term PPAs is energy storage? | 22% |
| chart_04 | AES_2022Q4_PRESENTATION.pdf | 5 | In AES's fourth quarter and full year 2022 financial review, what share of the 12.2 GW backlog was signed but not yet under construction? | 55% |
| chart_05 | AES_2022Q4_PRESENTATION.pdf | 6 | How many GW of AES's development pipeline (as of December 31, 2022) are located in CAISO? | 11.2 GW |
| chart_06 | AES_2022Q4_PRESENTATION.pdf | 11 | According to AES's PPA signings chart in its Q4 2022 financial review, how many GW of PPAs did AES sign in 2019? | 2.8 GW |
| chart_07 | AES_2022Q4_PRESENTATION.pdf | 19 | In AES's 2022 parent capital allocation, how much discretionary cash was used for investments in subsidiaries (in $ millions)? | $749 million |
| chart_08 | AES_2022Q4_PRESENTATION.pdf | 27 | As of December 31, 2022, how much of AES's recourse debt matures in 2025 (in $ millions)? | $900 million |
| chart_09 | AES_2022Q4_PRESENTATION.pdf | 28 | As of December 31, 2022, how much of AES's non-recourse debt was at its Utilities businesses (in $ millions)? | $4,975 million (26% of non-recourse debt) |
| chart_10 | AES_2022Q4_PRESENTATION.pdf | 29 | As of December 31, 2022, how much recourse debt did AES have, and what share of its total debt was it? | $3,600 million, 16% of total debt |
| chart_11 | JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf | 19 | According to Johnson & Johnson's Q4 2022 earnings presentation, what were J&J's adjusted earnings in Q4 2021 (in $ billions)? | $5.7 billion |
| chart_12 | JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf | 21 | According to Johnson & Johnson's Q4 2022 earnings presentation, what were J&J's full-year 2022 adjusted earnings (in $ billions)? | $27.0 billion |
| chart_13 | JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf | 22 | What were Johnson & Johnson's worldwide Oral Care sales in Q4 2022 (in $ millions)? | $370 million |
| chart_14 | JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf | 23 | Which Johnson & Johnson Pharmaceutical therapeutic area had the largest worldwide sales in Q4 2022, and what were those sales (in $ millions)? | Immunology, $4,118 million |
| chart_15 | JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf | 24 | What were Johnson & Johnson MedTech's worldwide Vision sales in Q4 2022 (in $ millions)? | $1,145 million |
| chart_16 | JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf | 26 | What was Johnson & Johnson's MedTech segment adjusted income before tax in Q4 2022 (in $ billions)? | $1.7 billion |

How each was checked: I read every value off the 150 dpi render. I confirmed that no prose or table on the same slide states it, and I searched the whole deck's text layer for the answer string. Two drafted questions were **dropped** because the value also appears in an appendix table: AES MCAC Adjusted PTC (p17, repeated on p30) and J&J FY2021 GAAP EPS (p21, repeated on p38). `chart_07` uses $749M, not the $494M dividend, because $494 also appears in the p24 table.

## 8. Decisions

1. **Project location.** The working folder (`./`, now the repo root) was empty and not a clone of upstream, so the project lives at the root, not in `pixel_vs_parse/`.
2. **Python 3.12, not 3.11.** `pixelrag` declares `Requires-Python >=3.12`. I recreated the `.venv` I had just made with uv's 3.12.14.
3. **Installed `pixelrag[index,pdf,serve]`.** The requested `[index,pdf]` does not include fastapi or uvicorn, which `pixelrag serve` needs.
4. **Smoke config.** The README's single-file `path: ./paper.pdf` indexes nothing, so I used `path: ./docs` with the PDF inside. Everything else was verbatim. The README-exact config and logs are kept as `pixelrag_readme_exact.yaml` and `*_attempt*.log`.
5. **Pre-downloaded the model** so the build timing measures indexing, not the 4 GB download. `HF_HUB_OFFLINE=1` was set for serve (the cache was complete).
6. **Serve workarounds:**
   - Pass `--articles-json` and `--tiles-dir` explicitly.
   - Use a wrapper that imports torch before faiss.
   - Set `KMP_DUPLICATE_LIB_OK=TRUE`. This is "unsafe", so I validated the output against numpy.
   - Do not patch site-packages.
7. **Document selection.**
   - Ranked documents by open-source question count and took the six with 4 or more questions.
   - Filled to 10 with 3-question documents that add new sectors: Utilities (AES), Communication Services (Verizon), Health Care (J&J). Best Buy and MGM add a smaller 10-K and an earnings release.
   - Skipped PepsiCo 2022 10-K (503 pages, 5 questions). It is the one "giant doc" case where there was a choice, at the cost of the Consumer Staples sector.
   - J&J over CVS (213 pages) and Pfizer (FY2021) for Health Care, because J&J's FY2022 10-K matches the FY2022 deck used in Step 3.
   - Result: 10 docs, 10 companies, 8 sectors, 44 questions (no need to go to 15 docs).
8. **PDF fetch.** The 10 PDFs were written out from blobs already in the local partial clone and checked byte-identical by git blob hash. No extra download. Raw URLs are recorded in `data/pdf_sources.json`.
9. **Multi-evidence questions** (6 of 44): `page` is the first evidence page as FinanceBench lists it. All pages go in an extra `evidence_pages` list, and the evidence texts are joined with `---`.
10. **Extra fields** in `questions.json`: `evidence_pages` and `financebench_id`, for traceability. IDs are `fb_<financebench number>` and `chart_NN`.
11. **Type rule.** The type is where the answer-bearing evidence sits on the rendered page: prose or bullets = `text`; a financial statement or other grid = `table`; a chart = `chart`. Judgement answers derived from a statement's structure count as `table` and are flagged.
12. **Chart decks.** I used the official IR-hosted Q4 2022 decks for Verizon (verizon.com), AES and J&J (q4cdn IR hosts).
   - Skipped AMD: the official deck is HTML only (SEC exhibit), and the only PDF is a Seeking Alpha copy.
   - Skipped Boeing: no official PDF URL was found.
   - Deck filenames follow FinanceBench style: `<COMPANY>_2022Q4_PRESENTATION.pdf`.
13. **16 chart questions instead of 15.** That is 1–2 per slide across 14 slides, preferring labelled bars, pies and donuts where you need the legend or position to know which number answers the question.
14. **What gets committed.** The 3 MB of chart PNGs are committed so you can check them quickly. The PDFs are not, per `.gitignore`.
15. **Prep scripts live in `data/scripts/`**: `financebench_subset.py` and `build_questions.py`. All tags and reasons are in the code.
16. **Commit timing.** I made the single commit after writing this report, so the report is included.

## 9. Problems and how I handled them

| # | Problem | Handling |
|---|---|---|
| 1 | `pixelrag` needs Python ≥3.12 (uv resolver error on 3.11) | Recreated the venv with 3.12.14 |
| 2 | README example: `source.path: ./paper.pdf` gives "Rendering 0 documents" and the build crashes in FAISS (`No shard files found!`, exit 1). Cause: `LocalSource` does `Path(path).rglob("*")`, which returns nothing for a file | Pointed the config at a folder holding the PDF |
| 3 | `pixelrag[index,pdf]` has no fastapi or uvicorn, so serve can't run | Added the `[serve]` extra |
| 4 | README serve command fails with `FileNotFoundError: './articles.json'`. `--articles-json` and `--tiles-dir` default to the current folder, not `--index-dir` | Passed both explicitly |
| 5 | Serve segfaults while transformers loads weights in threads, because faiss (imported first) and torch each ship `libomp.dylib`. Reproduced in isolation: faiss first crashes; torch first or `OMP_NUM_THREADS=1` works | Wrapper imports torch first |
| 6 | First search then aborts with `OMP: Error #15 ... libomp.dylib already initialized` | `KMP_DUPLICATE_LIB_OK=TRUE`; results checked identical to a faiss-free numpy ranking |
| 7 | Every serve log line raised `KeyError: 'req'` (non-fatal noise; the filter is on the root logger, not its handlers), hiding the real errors | The wrapper adds the filter to the handlers |
| 8 | Serve has no `mps` option, so query encoding runs on CPU (6.8 s cold, 0.58 s warm) | Noted; this affects Method C latency comparisons |
| 9 | Index side embeds with prompt "What is shown in this image?" and no system instruction; the query side uses the system instruction "Retrieve images or text relevant to the user's query." | Upstream design; noted for Method C |
| 10 | **My error:** `git ls-tree -l` in the blob-less sparse clone lazily fetched blobs. About 241 of the 368 PDFs (422 MB) landed in `scratch/financebench_repo/repo/.git` before I stopped it. No files were checked out | Stopped the task and switched to the GitHub tree API for sizes. Reused the already-present blobs for the 10 selected PDFs. Safe to delete `scratch/financebench_repo/` |
| 11 | FinanceBench README field names don't match the data (`evidence_doc_name` → `doc_name`, `comany_sector_gics` → `gics_sector`) | Used the real field names |
| 12 | The FinanceBench GitHub repo has no LICENSE file | Its Hugging Face dataset card (`PatronusAI/financebench`) declares `cc-by-nc-4.0`; credited as CC BY-NC 4.0 |
| 13 | Chart data labels in all three decks are vector text (extractable), not pixels | Kept them, picked values stated nowhere else in prose or tables, and raised it as decision 1 |
| 14 | FAISS warning: "clustering 35 points to 1 centroids: please provide at least 39 training points" | Harmless at this size; the real corpus (~1.5k vectors) gets nlist ≈ 36 |
| 15 | No `timeout` command on macOS | Used a polling loop instead |

### Files produced
- `data/questions.json`: the frozen question set (60 questions).
- `data/financebench_subset.json`: the 44 selected FinanceBench rows with both stated and 1-indexed pages.
- `data/page_check.json`: per-evidence overlap scores at offsets -1 to +2.
- `data/pdf_sources.json`: URL, sha256 and page count for each PDF.
- `data/chart_pages/*.png`: 14 chart slides at 150 dpi.
- `data/scripts/`: the scripts that rebuild the above.
- `scratch/smoke_test/` (gitignored): `pixelrag.yaml`, `pixelrag_readme_exact.yaml`, build and serve logs for every attempt, `search_response_n1.json`, `search_response_n5.json`, `serve_wrapper.py`, and the built `paper_index/`.
