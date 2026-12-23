# pixel_vs_parse — Step 2: retrieval

Run 2 of the benchmark: build the retrieval side of every method over the same 13 PDFs (1,456 pages) and score retrieval only, with no answer generation yet. Machine: Apple M5, 10 cores, 16 GB RAM, macOS 27.0. Everything ran in process on MPS (layout detection on CPU). No `pixelrag serve`, no `KMP_DUPLICATE_LIB_OK`.

## 1. Summary

**What was built**

| | Method | Status |
|---|---|---|
| A | Text RAG: PyMuPDF text, 400-token chunks (50 overlap, per page), Qwen3-VL-Embedding-2B text embeddings, cosine search | built, scored |
| B | Same chunks as A + one summary per detected table/figure | **detection built** (DocLayout-YOLO: 1,080 crops, 919 tables + 161 figures on 664 pages). **Summaries not generated: no API key was set** (no `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` or `OPENAI_API_KEY` in the environment, shell profiles, a project `.env` or `launchctl`, and no `ant` CLI). So B's index is exactly A's and its scores equal A's. The summarizer is written but has never been run. |
| C1 | PixelRAG as shipped (`pixelrag index build`, base Qwen3-VL-Embedding-2B), retrieved in process with numpy | built, scored; numpy and upstream FAISS agree on the top-1 page for 60/60 questions |
| C2 | PixelRAG + the paper's LoRA (`lora_vit/ckpt200`) applied to pages **and** queries | built, scored; required working around an upstream bug (see Problems) |
| D | ColQwen2.5 (`vidore/colqwen2.5-v0.2`) | **not built: stopped by the ~90 min time cap.** Measured 3.0–5.5 s/page, projecting 97–126 min for 1,456 pages. 128 pages are embedded and kept, so the build resumes with `--no-cap`. |

**Headline numbers** (60 questions, k = 5; a hit means the right doc and an evidence page):

| Method | hit@1 | hit@5 | doc hit@5 | text hit@5 (19) | table hit@5 (25) | chart hit@5 (16) |
|---|---:|---:|---:|---:|---:|---:|
| A: text RAG | 30% | 53% | 92% | 37% | **64%** | 56% |
| B: detect only (no summaries, = A) | 30% | 53% | 92% | 37% | 64% | 56% |
| C1: PixelRAG (base) | 23% | 52% | 87% | 26% | 44% | 94% |
| C2: PixelRAG + paper LoRA | 25% | 52% | 83% | 16% | 48% | **100%** |
| D: ColQwen2.5 | not built (time cap) | | | | | |

- **Overall, pixels and text are tied: hit@5 is 52% for PixelRAG vs 53% for text.** The overall number hides a strong split by question type.
- **Charts:** PixelRAG finds the chart page in its top 5 for 15/16 (C1) or 16/16 (C2) questions, vs 9/16 for text RAG.
- **Text and table questions over 10-Ks:** text RAG is clearly better. C1 puts a correct page at rank 1 for **0 of 19** text questions; text RAG manages 3/19.
- **By document kind (hit@5):** text RAG gets 19/37 on 10-K questions vs 13/37 for C1 and 12/37 for C2. On earnings decks and releases, C1 gets 18/23 and C2 19/23, vs 13/23 for text.
- **Wrong company:** PixelRAG's top-1 page is from the wrong company 12 (C1) and 14 (C2) times out of 60, vs 7 for text. 10-K pages rarely show the company name, and the page is embedded at about 100 dpi (see section 3, C1).
- **The paper's LoRA (C2) doesn't help here:** same hit@5 overall (52%), better on tables and charts, worse on text questions (hit@5 16% vs 26%).
- Sample sizes are small: one question is 1.7 points overall and 4–6 points within a type. Read differences of one or two questions as noise.

**Decisions for you**

1. **B summaries.** Set `ANTHROPIC_API_KEY` and run `.venv/bin/python -m methods.detect_summarize.summarize`, then `... detect_summarize build` and `eval.score_retrieval --method B`. The dry run estimates **~$0.32** for all 1,080 crops on `claude-haiku-5-5`, against the $10 cap. Only the Anthropic path is implemented; tell me if you'd rather use Gemini or OpenAI.
2. **chart_02 and chart_08 are no longer chart-only.** Their values also appear in 10-K text tables (section 2), so a text method can now hit them via the 10-K page; text RAG's chart_08 top-1 is AES 10-K p167. Their `tag_reason` still says the value is only in a chart on its page, which is true of that page but not of the corpus. I left both questions as they are. Keep them, relabel them, or swap them out?
3. **chart_10** (AES recourse debt $3,600M, 16%): the 10-K gives a *different* total recourse debt ($3,894M carrying value, $3,925M principal). Not a duplicate, but a reader with both documents could give a different answer. Consider scoping the question to "the presentation".
4. **`evidence_pages` format.** Cross-document pages are stored as `{"doc", "page"}` objects next to plain ints (ints = pages of `doc`). The scorer handles both. OK, or would you prefer a separate field?
5. **D (ColQwen2.5).** It needs ~97 min or more on this machine, over the ~90-min guideline, so it is stopped and resumable. Run `colqwen build --no-cap` (about 85 more min) if you want D in the comparison.
6. **Upstream bug.** `pixelrag serve --peft-adapter` silently does nothing with the published adapter (section 7). Worth reporting to the PixelRAG authors?

## 2. Cross-document duplicate check (fix 2)

`data/scripts/chart_dup_check.py` searched the PyMuPDF text layer of all 12 other PDFs for each chart answer, in several number formats (e.g. `27.6` / `27,6xx`, `4,975`, `22%`). It printed every hit with context, and I then reread the same company's 10-K with no keyword filter. Raw hits: `data/chart_dup_hits.json`.

| id | answer (deck page) | cross-document result |
|---|---|---|
| chart_01 | Service & other 4Q22 $27.6B (Verizon p3) | none. The 10-K has annual figures only; `27,605` is 2021 operating expenses. |
| chart_02 | Total Wireless service revenue 2021 $68.5B (Verizon p3) | **duplicate: VERIZON_2022_10K p102**, segment note "Total Wireless service revenue … 2021 $68,469" ($M). **Added.** |
| chart_03 | energy storage 22% of backlog (AES p5) | none. The 22% hits are unrelated (Panama demand, MCAC growth, tax rate, pension allocation). |
| chart_04 | 55% signed, not under construction (AES p5) | none |
| chart_05 | CAISO 11.2 GW (AES p6) | none. `11.2` does not appear in the AES 10-K. |
| chart_06 | 2019 PPAs 2.8 GW (AES p11) | none |
| chart_07 | investments in subsidiaries $749M (AES p19) | none |
| chart_08 | recourse debt maturing 2025 $900M (AES p27) | **duplicate: AES_2022_10K p166** (recourse debt table: 3.30% senior note, final maturity 2025, $900), **p167** (principal due under recourse debt: 2025 $900), **p218** (Schedule I "Future maturities of recourse debt": 2025 $900). **All three added.** |
| chart_09 | Utilities non-recourse debt $4,975M, 26% (AES p28) | none. The 10-K does not split non-recourse debt by Utilities/Generation. |
| chart_10 | recourse debt $3,600M, 16% (AES p29) | **not a duplicate, but conflicting:** the 10-K's total recourse debt is $3,894M (p166–167, p218). The deck's $3,600M matches principal minus the $325M revolver draw. Not added; see decision 3. |
| chart_11 | Q4 2021 adjusted earnings $5.7B (J&J p19) | none (non-GAAP quarterly figures are not in the 10-K) |
| chart_12 | FY2022 adjusted earnings $27.0B (J&J p21) | none |
| chart_13 | Oral Care Q4 $370M (J&J p22) | none (the 10-K has full-year sales only) |
| chart_14 | Immunology Q4 $4,118M (J&J p23) | none |
| chart_15 | Vision Q4 $1,145M (J&J p24) | none |
| chart_16 | MedTech adj. income before tax Q4 $1.7B (J&J p26) | none. The `$1.7 billion` hits in the J&J 10-K are a swap value and a GILTI tax item. |

Only `evidence_pages` changed in `data/questions.json` (chart_02 and chart_08); `git diff` shows nothing else. The change is generated by `CHART_EXTRA_PAGES` in `data/scripts/build_questions.py`. Its effect on scores: text RAG's chart hit@1 rises from 31% to 38% (chart_08's top-1 is AES 10-K p167). No other method's chart scores changed.

## 3. Methods

All methods return `retrieve(question, k=5) -> [{doc, page (1-indexed), score, ...extras}]`; shared code is in `methods/common.py`. Each one indexes the same 13 PDFs. Every page image any method uses (B's detector, D, the example figures) is one of the 200-dpi JPEGs that C1's PixelRAG build rendered, so all image methods see the same pixels.

**Shared embedding setup (A, B, C1, C2).** Model `Qwen/Qwen3-VL-Embedding-2B` (HF snapshot `9f2f7e7`), fp16 on MPS, SDPA attention, loaded the way `pixelrag_embed.embed_cpu` loads it.
- **Query side:** a copy of upstream `pixelrag_serve.api._encode_queries`, copied because importing that module also imports faiss. The system turn is "Retrieve images or text relevant to the user's query.", the user turn is the question, and the vector is the last token of `model.model(...).last_hidden_state`, L2-normalized.
- **Document side:** mirrors PixelRAG's page side. A single user turn with no instruction, so the model's chat template inserts its default system prompt "Represent the user's input." for pages and text alike. The vector is the last token of the final hidden state, L2-normalized. The only difference from PixelRAG is that the user turn holds the chunk text instead of `[page image, "What is shown in this image?"]`.
- **Checks:**
  - `hidden_states[-1]` equals `last_hidden_state` exactly in transformers 5.27.1.
  - The template inserts the same default system prompt for image and text user turns.
  - Batched (right-padded) and one-at-a-time encodings agree to cos ≥ 0.99999.
  - fp16-on-MPS and fp32-on-CPU query vectors agree to cos ≥ 0.99999, with identical hit outcomes on all 60 questions.

### A: text RAG (`methods/text_rag/`)
- `page.get_text()` per page (PyMuPDF 2.3). 1,446 of 1,456 pages have text; the other 10 are image-only and get no chunks.
- Chunks of 400 tokens with 50 overlap (stride 350), counted with the embedding model's own tokenizer and cut at token offsets. Chunks never cross pages, and each keeps its doc and page. 3,676 chunks; median 400 tokens.
- Search: dot product of normalized fp16 vectors. A page's score is its best chunk; the method returns the top 5 distinct pages.
- **Build 16.0 min** (8 s chunking + 951 s embedding at 3.9 chunks/s). **Index 19.8 MB** (5.7 MB chunk text + 15.1 MB vectors). Cost $0.

### B: detect + summarize (`methods/detect_summarize/`)
- **Detection:** DocLayout-YOLO 0.0.4, checkpoint `juliozhao/DocLayout-YOLO-DocStructBench` (`doclayout_yolo_docstructbench_imgsz1024.pt`, snapshot `8c3299a`), off the shelf, run in its own venv (`.venv-layout`; AGPL-3.0, separate process).
  - Settings: `imgsz=1024`, kept classes `table` and `figure`, confidence ≥ 0.25, boxes under 1% of the page dropped, 12 px padding.
  - Output: 1,080 crops in `indexes/detect_summarize/crops/<doc>/p<page>_<n>_<class>.jpg` (919 tables, 161 figures, on 664 pages), plus `detections.jsonl`.
  - Coverage: a table or figure was detected on the evidence page of 16/16 chart questions and 24/25 table questions. The miss is fb_00476, whose evidence is the AmEx 10-K cover page.
- **Detection time:** 47 min on CPU, measured while C1 was embedding on the same machine. In a 20-page solo test it ran at ~0.5 s/page, which would be ~12 min for the corpus.
- **Summaries: skipped (no API key).** `summarize.py` is written but has never been run:
  - Model: Anthropic SDK, `claude-haiku-5-5`, effort low. Crops are downscaled to ≤1568 px on the long edge.
  - Prompt asks for every label, category, period, unit and key number with what it refers to.
  - Caching: one cached line per crop. Tokens and $ are tracked per call, with a hard $10 cap checked before each call.
  - Cost: the dry run estimates ~1.26M input + ~0.38M output tokens ≈ **$0.32**.
- **Index:** A's chunk vectors plus one vector per summary, embedded with the same document-side encoder. A summary hit returns its page plus `crop`.
- **Build** so far = A (16.0 min) + detection (47 min) = 62.9 min. Index = A's 19.8 MB, plus 167 MB of crops. API cost $0.00.

### C1: PixelRAG, base model (`methods/pixelrag/`)
- `pixelrag index build -c methods/pixelrag/pixelrag_c1.yaml`: source `data/pdfs`, model `Qwen/Qwen3-VL-Embedding-2B`, device auto (MPS), output `indexes/pixelrag/c1`. pixelrag 0.4.0, unmodified.
- Pages: pdf2image renders at 200 dpi (JPEG q85), one chunk per page. `embed_cpu` then shrinks each page to ≤875 px wide, so a letter 10-K page is embedded at ~868×1120 (about 100 dpi). The build also writes a FAISS IVF index (nlist 36).
- Retrieval: read `embeddings/shard_000.npz` and `articles.json` and do exact cosine search in numpy. Mapping: `doc = basename(url)`, `page = tile_index + 1`.
- **Cross-check against FAISS** (`check_faiss.py`, run as two processes): upstream's default `nprobe` = 128 ≥ nlist, so FAISS also searches exhaustively here. Same top-1 page for 60/60 questions; identical top-5 lists for 58/60. The 2 differences are rank-4/5 swaps with score gaps of ~1e-4, from fp16 noise between batched and single query encoding.
- **Build 49.0 min** wall: render 95 s, embedding 47 min (≈2 s/page for 10-K pages, ≈1.2 s/page for slides), FAISS 2 s.
- **Index:** 5.8 MB of vectors + metadata. Stored besides that: 710 MB of page JPEGs and the 12 MB FAISS file (built by upstream, not used by our search). Cost $0.

### C2: PixelRAG + the paper's LoRA (`methods/pixelrag/build_c2.py`)
- **Adapter:** `Chrisyichuan/wiki-screenshot-embedding-lora`, subfolder `lora_vit/ckpt200`, snapshot `d2d93b9`. This is the checkpoint the PixelRAG README links. LoRA r=32 on the LLM (q/k/v/o) and the ViT (attn.qkv, attn.proj, mlp fc1/fc2).
- **How it was built, without patching site-packages:**
  1. Load the base model in fp32.
  2. Apply the adapter with peft 0.22.0 to the **inner** `Qwen3VLModel` (`model.model`), which is where the adapter's keys point.
  3. `merge_and_unload`, assert that the weights changed (max Δ ≈ 1e-4 in both LLM and ViT), and save fp16 to `indexes/pixelrag/c2_merged_model/`.
  4. Run upstream `python -m pixelrag_embed.embed_cpu` unchanged on C1's page renders with `--model` pointing at the merged model.
  5. Queries are encoded with the same merged weights.
- So the adapter is applied to both pages and queries. Page vectors moved only modestly (mean cosine to C1 = 0.988, min 0.919).
- **Build 45.3 min** (merge 97 s + embedding 2,620 s ≈ 1.8 s/page; nothing else heavy was running). **Index 5.7 MB** of vectors. It reuses C1's page JPEGs; the merged model copy is 4.0 GB. Cost $0.

### D: ColQwen2.5 (`methods/colpali/colqwen.py`)
- Model `vidore/colqwen2.5-v0.2` (MIT; snapshot `dcbe8d9`), a LoRA on `vidore/colqwen2.5-base` (Qwen2.5-VL-3B, snapshot `9290812`). colpali-engine 0.3.18 in its own venv (`.venv-colpali`, torch 2.13.0, transformers 5.27.1). bf16 on MPS, default processor (≤768 visual tokens per page), batch 2.
- Pages: the same C1 renders. Index: one multi-vector (n_tokens × 128, fp16) per page, scored with MaxSim (`processor.score_multi_vector`).
- **Outcome: stopped and not scored, per your rule.**
  - First try: segfault while loading (see Problems). Fixed by loading on CPU first.
  - Second try: the 24-page probe ran 3.0 s/page on slides (projected 74 min). The rate then grew to 4.3 and 5.5 s/page on the AES 10-K (parts 1–2), which projects about 2 h.
  - Third try: resumed after adding `torch.mps.empty_cache()` after every batch. The probe on 10-K pages gave 3.86 s/page, projected 97 min, over ~90, so the build stopped itself.
  - About 12 min of MPS time spent; 128/1,456 pages embedded (`indexes/colpali/parts/`).
- To finish: `.venv-colpali/bin/python -m methods.colpali.colqwen build --no-cap` (resumes, about 85 more min), then `.venv-colpali/bin/python -m eval.score_retrieval --method D` and `--summarize`.
- Not tried, because it would stop being ColQwen as shipped: fewer visual tokens per page (`max_num_visual_tokens`), or a smaller model.

## 4. Results

### Overall

| Method | hit@1 | hit@5 | doc hit@5 | build time | index size | + stored images/model | avg query | API cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A: text RAG | 30% | 53% | 92% | 16.0 min | 19.8 MB | – | 75 ms | $0.00 |
| B: detect only (no API key, no summaries: index = A) | 30% | 53% | 92% | 62.9 min | 19.8 MB | 166.8 MB (table/figure crops) | 65 ms | $0.00 |
| C1: PixelRAG (base) | 23% | 52% | 87% | 49.0 min | 5.8 MB | 722.0 MB (200-dpi page JPEGs + 12 MB upstream FAISS file, unused by numpy search) | 90 ms | $0.00 |
| C2: PixelRAG + paper LoRA | 25% | 52% | 83% | 45.3 min | 5.7 MB | 4.0 GB (merged LoRA model copy (page JPEGs shared with C1)) | 120 ms | $0.00 |

### By question type

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 | text doc@5 | table doc@5 | chart doc@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: text RAG | 16% | 37% | 36% | 64% | 38% | 56% | 95% | 92% | 88% |
| B: detect only (no API key, no summaries: index = A) | 16% | 37% | 36% | 64% | 38% | 56% | 95% | 92% | 88% |
| C1: PixelRAG (base) | 0% | 26% | 16% | 44% | 62% | 94% | 84% | 80% | 100% |
| C2: PixelRAG + paper LoRA | 0% | 16% | 20% | 48% | 62% | 100% | 74% | 80% | 100% |

Index size = what search needs (vectors, chunk text, metadata). The next column is what is stored besides that so the method can return an image (page renders or crops) or, for C2, the merged model.
Build time excludes one-off model downloads. Avg query = encode the question + search, model already loaded.
B's build time = A's build + layout detection (47 min on CPU while C1's build was using the machine; ~0.5 s/page, about 12 min, when run alone). C2's = merging the adapter + embedding (it reuses C1's page renders).

D (ColQwen2.5, vidore/colqwen2.5-v0.2) was not scored: stopped by the ~90 min time cap (128/1456 pages embedded, projected 97-126 min for the full corpus on this machine).

Notes:
- **One question = 1.7 points overall,** 5.3 (text), 4.0 (table) or 6.3 (chart) points within a type.
- **By source document (hit@5):** on 37 questions over 10-Ks, A 19, C1 13, C2 12. On 23 questions over decks and earnings releases (the 16 chart questions on the three decks plus 7 FinanceBench questions: 4 on the Ulta release, 3 on the MGM release), A 13, C1 18, C2 19.
- **Top-1 page from the wrong company:** A 7/60, C1 12/60, C2 14/60.
- **Effect of the cross-document duplicates (fix 2):** only A/B's chart_08 changes (top-1 = AES 10-K p167), raising chart hit@1 from 31% to 38%.
- **Query time** includes encoding the question on MPS. All four methods stay under 0.15 s per query.

Full raw results (top 5 per question, with scores) are in `results/retrieval/<method>.jsonl`. Machine-readable metrics are in `results/retrieval_metrics.json`.

## 5. Example cases (`results/examples/`)

Each image shows the gold page, then each method's top-1 page (green border = hit, red = miss). B is left out because it currently equals A.

- **`chart_07.png` (pixels win on a chart):** "$749M of discretionary cash went to investments in subsidiaries" exists only as a pie-slice label on AES deck p19. C1 and C2 rank that slide first; text RAG ranks a 10-K cash-flow schedule first and never reaches the slide in its top 5.
- **`fb_00585.png` (text wins; PixelRAG picks the wrong company):** for Boeing's effective tax rate, text RAG's top hit is the Boeing income statement (gold). Both PixelRAG variants return Johnson & Johnson's tax-rate reconciliation page, which looks right but belongs to another company. Nothing in a 10-K page image says whose filing it is.
- **`fb_01028.png` (pixels win on a 10-K table):** for American Express's geographies, C1 and C2 rank the "Geographic Operations" table page first. Text RAG ranks a list of subsidiaries full of country names first and misses the gold page in its top 5.

## 6. Decisions

1. **Cross-document evidence format:** `{"doc", "page"}` objects inside `evidence_pages`, next to ints, rather than a new field, because you asked that nothing else in `questions.json` change. Gold set = int pages of `doc` ∪ object pages; empty falls back to `page`. Doc hit@5 accepts any gold document.
2. **Duplicate rule:** a page counts only if it states the same number for the same item and period. For chart_08 that meant all three 10-K pages that list 2025 recourse debt as $900M. chart_10's different total was not added.
3. **One shared page render:** C1's 200-dpi JPEGs serve B's detector, D and the figures, rather than rendering separately per method.
4. **Text encoding mirrors PixelRAG's page side** (same model, prompt structure, pooling, dtype), so A vs C1 differs only in text vs image input. No document title or company name is prepended to chunks, because PixelRAG pages don't get one either. This makes the "wrong company" failure a property of the content, not of extra metadata.
5. **fp16 on MPS for every Qwen3-VL-Embedding pass,** queries included. Upstream index build uses fp16 on MPS; upstream serve would use fp32 on CPU or bf16 elsewhere. Checked: re-encoding all 60 questions in fp32 on CPU (what upstream serve does on CPU) gives query vectors with cos ≥ 0.99999 to ours, the same C1 top-1 page for 60/60 questions and identical hit@1/hit@5 outcomes for 60/60.
6. **Chunk size in model tokens:** 400 tokens with 50 overlap, using the Qwen tokenizer and offsets, so chunk sizes are exact for the embedder.
7. **B with no key:** I followed your rule (build detection, skip summaries). I didn't substitute a local VLM, because that would change what B measures. I did write and dry-run the summarizer so the remaining step is one command.
8. **B's model choice:** `claude-haiku-5-5` ("small, fast vision model"), effort low, crops capped at 1568 px. Only Anthropic is implemented, since that's the key I'd expect you to set. Untested against the live API.
9. **C2 checkpoint:** `lora_vit/ckpt200`, the one the PixelRAG README links. The adapter repo's README calls `dora_ls005/ckpt150` its "most well-rounded" checkpoint, so that one is an easy follow-up.
10. **C2 applied via a merged checkpoint plus upstream `embed_cpu`,** so the page side runs upstream code unchanged.
11. **Layout detector:** DocLayout-YOLO DocStructBench (has `table` and `figure` classes, runs on a Mac, no training). Threshold 0.25, minimum area 1%, 12 px padding, run in its own venv because of its ultralytics fork and AGPL license.
12. **ColQwen setup:** `vidore/colqwen2.5-v0.2` at default settings (≤768 visual tokens per page), bf16 on MPS, own venv (colpali-engine 0.3.18 brings torch 2.13.0). Hard time cap: a 24-page probe at the start of each run, then a check after every 64-page part. The build stops and keeps its parts if the projection exceeds ~90 min. I made one bounded fix attempt (MPS cache release) before accepting the stop.
13. **Timing definitions:**
    - Build time = wall time of the build step, excluding model downloads.
    - Avg query = encode + search with the model already loaded (one warm-up query excluded).
    - Index size = what search needs. Page images, crops and model copies are listed separately.
14. **Metrics:** hit@1, hit@5 and doc hit@5 as specified. B is listed with an explicit "no summaries" label rather than dropped.

## 7. Problems and how I handled them

1. **No vision API key anywhere** (env, shell profiles, project `.env`, `launchctl`, no `ant` CLI). B summaries skipped as instructed; summarizer written plus a cost estimate.
2. **`pixelrag serve --peft-adapter` is a silent no-op with the published adapter.** Serve wraps the outer `Qwen3VLForConditionalGeneration` in `PeftModel`. The adapter's keys are relative to the inner `Qwen3VLModel` (`base_model.model.language_model…`, `…visual…`). peft logs "Found missing adapter keys", and after `merge_and_unload` every weight is unchanged (measured max Δ = 0.0). Fixed for C2 by applying the adapter to `model.model` (see C2).
3. **The index build has no adapter option at all,** so C2 needed the merge-and-save route.
4. **faiss + torch in one process crash on macOS** (duplicate libomp). `pixelrag_serve.api` imports faiss at module level, so I copied its query encoder instead of importing it. The FAISS cross-check runs in a separate, torch-free process.
5. **Method A's first build thrashed memory** (14 GB process, 9.6 GB swap). Calling `model(..., output_hidden_states=True)` also computes LM-head logits for every token, ~1 GB per batch of 8×400 tokens. I stopped it and switched to `model.model(...).last_hidden_state`, verified bit-identical. The rebuild ran clean in 16 min.
6. **ColQwen segfaulted while loading** (exit 139). The crash is in transformers 5.27.1's threaded weight loading (`core_model_loading`) while it loads the LoRA with `device_map="mps"`. Fixed by loading on CPU and then moving to MPS.
7. **Overlapping jobs:** detection (CPU) ran during C1's embedding, so its 47 min is pessimistic (~12 min alone). C2, run alone, embedded at a similar rate to C1, so C1's time is representative. The main cost driver is visual tokens per page (10-K pages have ~1.7× a slide's).
8. **chart_02 and chart_08 `tag_reason`** now overstates "chart-only" (the values are also in 10-K tables). Left unchanged per your instruction; see decision 2 in the summary.
9. **The FinanceBench cover-page question (fb_00476)** has no detected table or figure on its evidence page, because the evidence is the AmEx 10-K cover. Already flagged for human check in setup.
10. **ColQwen got slower as it ran** (3.0 → 5.5 s/page), so the probe underestimated. Fixed by releasing the MPS cache per batch and checking the projection after every part, not just once; it still projected 97 min and stopped (see D).
11. **Disk:** 29 GB free when the downloads finished; 26 GB free at the end. `indexes/` = 4.9 GB (4.0 GB of it is the merged C2 model, 0.7 GB page JPEGs); the two extra venvs = 2.1 GB. Model weights went to the Hugging Face cache; nothing else outside the project was written.
