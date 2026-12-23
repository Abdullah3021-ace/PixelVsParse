# pixel_vs_parse — Step 2b: finish retrieval

Run 2b finishes the retrieval side: question fixes, B's summaries, D's full build, and a second "company filter" setting. Every method is rescored in both settings. There is still no answer generation. Machine: Apple M5, 16 GB RAM, macOS 27.0. Everything ran in process on MPS: no `pixelrag serve`, no `KMP_DUPLICATE_LIB_OK`.

## 1. Summary

**All five methods are now built and scored.** B has all 1,080 summaries ($0.44), and D (ColQwen2.5) is fully built. Every number below comes from one rescoring pass with nothing else running.

**Headline** (60 questions, k = 5; a hit means the right doc and an evidence page; counts in brackets):

| Method | open hit@1 | open hit@5 | company hit@1 | company hit@5 | avg query (open) |
|---|---:|---:|---:|---:|---:|
| A: text RAG | 30% (18) | 53% (32) | 33% (20) | 58% (35) | 61 ms |
| B: detect + summarize | 18% (11) | **58% (35)** | 20% (12) | 60% (36) | 50 ms |
| C1: PixelRAG (base) | 23% (14) | 50% (30) | 30% (18) | 58% (35) | 83 ms |
| C2: PixelRAG + paper LoRA | 25% (15) | 52% (31) | 32% (19) | **65% (39)** | 94 ms |
| D: ColQwen2.5 | **33% (20)** | 53% (32) | **40% (24)** | 58% (35) | 351 ms |

- **Open corpus:** hit@5 sits between 50% and 58% for every method; one question is 1.7 points. Rank 1 is where they differ:
  - D is best at hit@1 (33%).
  - B is worst at hit@1 (18%), even though its hit@5 is the highest (58%).
- **Company filter:** every method gains at hit@5 (A +3 questions, B +1, C1 +5, C2 +8, D +3) and none loses any. With the filter, C2 leads hit@5 (65%) and D leads hit@1 (40%).
  - Almost all of the gain comes from the 35 questions on single-filing companies, where pages from other companies had been crowding out the right one.
  - The 25 questions on AES, J&J and Verizon search two documents (the Q4 deck and the 10-K), and on them the filter changes almost nothing (A +1 at hit@5, everyone else +0). Confusion between a company's deck and its 10-K stays.
- **By question type, the split from run 2 holds, and D sharpens it:**
  - Charts: D gets 14/16 at rank 1 and 16/16 in the top 5. C2 gets 16/16 in the top 5, while A and B get 9–10/16.
  - Tables: B is best (18/25 in the top 5), then A (16/25). D is worst (7/25).
  - Text questions: D has the best hit@5 (9/19); C1 and C2 put a gold page at rank 1 for 0/19.
- **B, detect + summarize:** the summaries help hit@5 but hurt hit@1.
  - Against A at hit@5, B wins 5 questions (fb_01028, fb_01351, fb_00685, fb_00605, chart_14) and loses 2 (fb_01077, fb_00215).
  - At rank 1, B loses 8 of A's hits and gains 1. A summary is B's top-1 item in 34 of 60 questions. Summary vectors tend to outscore text-chunk vectors, so in all 8 the summary of another table or chart from the same company takes rank 1. The gold page drops to rank 2–5 (7 of the 8) or out of the top 5 (1).
- **D, ColQwen2.5:**
  - Built in 129.9 min of embedding across runs 2 and 2b. One 64-page part ran about 9× slower because I let B's summary embedding share the GPU; I explain this under Decisions and problems.
  - The index is 268 MB, about 46× C1's.
  - A query takes 351 ms, about 4–7× the other methods, because it runs MaxSim over 1.1M token vectors.

**Decisions for you**

1. **Which setting feeds answer generation (run 3)?**
   - Open corpus tests whether a method can tell companies apart. Pixel methods are weak there, because a 10-K page image rarely names its company.
   - Company filter tests retrieval within the right filing, which is the realistic case when the question names the company.
   - My recommendation: generate answers on both. That's 60 × 5 × 2 = 600 calls. If you want only one, take the company filter.
2. **How B ranks summaries against text chunks.** B now ranks summaries and text chunks together by raw cosine, as the method describes, and that is what costs it rank 1. A rank fusion (e.g. RRF over the text-chunk list and the summary list) needs no rebuild. My recommendation: keep B as is and add "B + RRF" as an extra row next run. Or do you want B itself changed?
3. **fb_00585 (Boeing effective tax rate) evidence.** Boeing 10-K p24 states the rate directly: "Effective income tax rate (0.6)% 2022, 14.8% 2021". Only p55 (the income statement) is listed as evidence. B's top-1 is p24, so it scores a miss. Note that the gold answer ("0.62% in FY2022, -14.76% in FY2021") uses the opposite sign to Boeing's table. I left the question unchanged. Add p24 as an evidence page? That would give B +1 at hit@1; no other method has p24 in its top 5.
4. **D was resumed after its own guard stopped it.** The guard stopped the build at part 17 because that part's rate projected 328 min. The slowdown came from my running B's summary embedding at the same time, not from D. Resumed alone, it finished at 129.9 min of embedding, about 132 min wall across all sessions. That is under your 2.5 h limit, so I continued rather than stopping (section 3). Tell me if you'd rather D had been reported as stopped.

## 2. B: summaries

- **Count:** 1,080 summaries for 1,080 crops (919 tables, 161 figures, on 664 pages). 0 refusals, 0 API errors. 2 were truncated at the 2,048-token output cap, both long tables transcribed row by row:
  - AES 10-K p14, the generation portfolio list
  - Best Buy 10-K p66, the exhibit index

  Both keep their title, columns and most rows, so they stay in the index as they are.
- **Settings:** `claude-haiku-5-5`, effort low, thinking disabled (allowed on Haiku 5.5 at effort ≤ high; this is a transcription task), `max_tokens` 2048 (was 1024 in run 2's untested code). Crops are downscaled to ≤1568 px on the long edge, one call at a time.
- **Cost: $0.443** for 1,281,489 input tokens ($0.128) plus 629,700 output tokens ($0.315), against the $10 cap. The run-2 dry run estimated $0.32: output came in at 1.7× the estimate (a median of 493 output tokens per crop against the ~350 assumed).
- **Time:**
  - Summarizing: 46.7 min (≈2.6 s per crop).
  - Embedding the summaries: 31.1 min. This shared the GPU with D's build, so it is slower than it would be alone.
  - B's build total: 140.7 min = A 16.0 + detection 46.9 + summarizing 46.7 + summary embedding 31.1.
  - Index: 25.7 MB (A's 19.8 MB plus 1.7 MB of summary text and 4.2 MB of vectors). Crops: 167 MB.
- **Non-data crops:** about 37 crops (31 "figures", 6 "tables"; a regex count) are photos, portraits, logos or illustrations, 25 of them in the J&J deck. Haiku says so ("This image is a photograph, not a chart…") rather than inventing numbers. They stay in the index; they just add noise.
- **Where B's gold hits come from:** of B's 35 hit@5 questions, the first gold page came via a summary in 18 and via a text chunk in 17.

**Spot checks.** I compared each summary below against its crop image.

**1. Table (accurate)**: `indexes/detect_summarize/crops/AMERICANEXPRESS_2022_10K/p0155_0_table.jpg`
AmEx 10-K p155, the gold page of fb_01028. B hits at rank 1 via this summary; A misses the page in its top 5.

> This table is a segment financial summary from American Express's 2022 Form 10-K (AMERICANEXPRESS_2022_10K.pdf, page 155). It shows total revenues net of interest expense and pretax income (loss) from continuing operations by geographic segment for fiscal years 2022, 2021, and 2020, in millions of dollars.
>
> Columns: United States; EMEA(a); APAC(a); LACC(a); Other Unallocated(b); Consolidated.
>
> Rows and values:
>
> 2022
> - Total revenues net of interest expense: United States $41,396; EMEA $4,871; APAC $3,835; LACC $2,917; Other Unallocated $(157); Consolidated $52,862
> - Pretax income (loss) from continuing operations: United States 10,383; EMEA 550; APAC 376; LACC 500; Other Unallocated (2,224); Consolidated 9,585
>
> 2021
> - Total revenues net of interest expense: United States $33,103; EMEA $3,643; APAC $3,418; LACC $2,238; Other Unallocated $(22); Consolidated $42,380
> - Pretax income (loss) from continuing operations: United States 10,325; EMEA 460; APAC 420; LACC 494; Other Unallocated (1,010); Consolidated 10,689
>
> 2020
> - Total revenues net of interest expense: United States $28,263; EMEA $3,087; APAC $3,271; LACC $2,019; Other Unallocated $(553); Consolidated $36,087
> - Pretax income (loss) from continuing operations: United States 5,422; EMEA 187; APAC 328; LACC 273; Other Unallocated (1,914); Consolidated 4,296
>
> Keywords for search: American Express, segment results, geographic segments, United States, EMEA, APAC, LACC, Other Unallocated, total revenues net of interest expense, pretax income from continuing operations, 2020, 2021, 2022, millions, 10-K, consolidated.

*Check:* Accurate: all 36 numbers (3 years × 2 rows × 6 columns) match the crop, including the parenthesized negatives. It names the four regions the question asks about.

**2. Table (accurate)**: `indexes/detect_summarize/crops/BESTBUY_2023_10K/p0040_0_table.jpg`
Best Buy 10-K p40, the gold page of fb_00685. B ranks it 3rd via this summary; A misses it in its top 5.

> Title/topic: Consolidated statements of earnings summary (income statement) for fiscal years ended January 28, 2023, January 29, 2022, and January 30, 2021. Likely from Best Buy's 2023 Form 10-K (BESTBUY_2023_10K.pdf, page 40).
>
> Units: dollars in millions, except per share amounts; weighted-average shares in millions.
>
> Column headers: "Fiscal Years Ended" with January 28, 2023; January 29, 2022; January 30, 2021.
>
> Rows with values (FY2023 / FY2022 / FY2021):
> - Revenue: $46,298 / $51,761 / $47,262
> - Cost of sales: 36,386 / 40,121 / 36,689
> - Gross profit: 9,912 / 11,640 / 10,573
> - Selling, general and administrative expenses: 7,970 / 8,635 / 7,928
> - Restructuring charges: 147 / (34) / 254
> - Operating income: 1,795 / 3,039 / 2,391
> - Other income (expense) section header
>   - Investment income and other: 28 / 10 / 38
>   - Interest expense: (35) / (25) / (52)
> - Earnings before income tax expense and equity in income of affiliates: 1,788 / 3,024 / 2,377
> - Income tax expense: 370 / 574 / 579
> - Equity in income of affiliates: 1 / 4 / – (dash)
> - Net earnings: $1,419 / $2,454 / $1,798
> - Basic earnings per share: $6.31 / $9.94 / $6.93
> - Diluted earnings per share: $6.29 / $9.84 / $6.84
> - Weighted-average common shares outstanding section header
>   - Basic (shares, millions): 224.8 / 246.8 / 259.6
>   - Diluted (shares, millions): 225.7 / 249.3 / 263.0
>
> Key figures: FY2023 revenue $46,298M and net earnings $1,419M; FY2022 revenue $51,761M and net earnings $2,454M; FY2021 revenue $47,262M and net earnings $1,798M. Diluted EPS: $6.29 (FY2023), $9.84 (FY2022), $6.84 (FY2021).

*Check:* Accurate: every value (16 rows × 3 fiscal years) matches, and so do the fiscal-year end dates. The only blemish is a needless hedge ("Likely from").

**3. Chart (accurate)**: `indexes/detect_summarize/crops/JOHNSON_JOHNSON_2022Q4_PRESENTATION/p0023_0_figure.jpg`
J&J Q4 deck p23, the gold page of chart_14. B ranks it 2nd via this summary; A misses it in its top 5.

> Johnson & Johnson 2022 Q4 presentation (page 23, from JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf): donut chart of Q4 2022 sales by segment, showing reported growth and operational growth.
>
> Title (partially visible at top, cropped): sales by therapeutic area, Q4 2022 (text cut off).
>
> Legend:
> - Reported Growth (gray square)
> - Operational Growth¹ (blue square)
>
> Center total: $13,163 (millions, implied); total reported growth (7.4)%; total operational growth (2.5)%.
>
> Segments (label, sales, reported growth, operational growth):
> - Oncology: $3,927; 3.9%; 10.9%
> - CVM/Other³: $971; (4.2)%; (2.4)%
> - PH: $870; 2.3%; 6.9%
> - Immunology: $4,118; (5.4)%; (1.8)%
> - Infectious Diseases³: $1,540; (36.6)%; (31.4)%
> - Neuroscience³: $1,737; (2.8)%; 2.4%
>
> Footnotes marked by superscripts 1 and 3 appear on the slide. Logos: Johnson & Johnson (bottom left) and a partial logo at bottom right.
>
> Keywords: Johnson & Johnson, Q4 2022, sales by therapeutic area, donut chart, reported growth, operational growth, Oncology, Immunology, Infectious Diseases, Neuroscience, CVM/Other, PH, $13,163, (7.4)%, (2.5)%.

*Check:* Accurate: all 21 numbers (6 segments × sales and two growth rates, plus the centre total and its two rates) match. The crop cut off the slide title ("Pharmaceutical Highlights – 4th Quarter 2022"). Haiku flags the cut and correctly infers "sales by therapeutic area", though the word "Pharmaceutical" is lost.

**4. Chart (accurate)**: `indexes/detect_summarize/crops/VERIZON_2022Q4_PRESENTATION/p0003_0_figure.jpg`
Verizon Q4 deck p3, the gold page of chart_01 (and chart_02). B hits chart_01 at rank 1 via this summary.

> Title/topic: Total revenue (in $B), shown as two stacked bar comparisons with Y/Y growth callouts, from Verizon 2022 Q4 earnings presentation (page 3 of VERIZON_2022Q4_PRESENTATION.pdf).
>
> Chart header (partially cropped): "Total revenue ($B)"
>
> Legend entries:
> - Wireless equipment (gray segment)
> - Service & other (red segment)
>
> Left panel – quarterly comparison:
> - 4Q 2021: Total $34.1B; Service & other $26.7B; Wireless equipment segment (gray, unlabeled; implied ~$7.4B)
> - 4Q 2022: Total $35.3B; Service & other $27.6B; Wireless equipment segment (gray, unlabeled; implied ~$7.7B)
> - Callout: 3.5% Y/Y (arrow from 4Q 2021 to 4Q 2022)
>
> Right panel – full-year comparison:
> - 2021: Total $133.6B; Service & other $110.4B; Wireless equipment segment (gray, unlabeled; implied ~$23.2B)
> - 2022: Total $136.8B; Service & other $109.6B; Wireless equipment segment (gray, unlabeled; implied ~$27.2B)
> - Callout: 2.4% Y/Y (arrow from 2021 to 2022)
>
> Periods/units: 4Q 2021, 4Q 2022, 2021, 2022; dollars in billions ($B).

*Check:* Accurate: all 8 labelled values and both Y/Y callouts match. The 4 Wireless-equipment values are unlabelled in the chart; Haiku computes them correctly (34.1 − 26.7 = 7.4, and so on) and marks them as implied.

**5. Weak**: `indexes/detect_summarize/crops/AES_2022Q4_PRESENTATION/p0019_0_figure.jpg`
AES Q4 deck p19, the gold page of chart_07. B misses the slide in its top 5; C1 and C2 hit it at rank 1.

> This is a pie chart cropped from page 19 of AES_2022Q4_PRESENTATION.pdf. The visible portion shows only part of the chart and its title is cut off at the top edge; a partially visible label at the top reads "Parent...repayments" with a value beginning "$19" (partially cut off), followed by the word "...g" (cut off), suggesting a legend or label of the form "Parent Debt Repayments" and a related item ending in "...ing" (likely a financing or other category).
>
> Segments and labels (clockwise from the top):
> - Investments in Subsidiaries (purple, largest segment): $749
> - Shareholder Dividend (superscript 3) (blue/teal segment, left side): $494
> - Small green segment (unlabeled in the visible area, near the top-left; its label is cut off at the top, likely the "Parent ... repayments" item)
> - Small gray segment (unlabeled in the visible area, at the top; its label is cut off)
>
> Units are not shown in the visible portion but the values are presumably in millions of US dollars. The chart appears to show the uses or allocation of parent-level cash/sources of funds, likely from AES Corporation's Q4 2022 earnings presentation, with the pie representing the total of these categories (sum of visible values: $749 + $494 plus the smaller unlabeled segments).
>
> Search terms that would locate this chart: "AES 2022 Q4 presentation parent cash uses," "Investments in Subsidiaries $749," "Shareholder Dividend $494," "Parent debt repayments," "AES_2022Q4_PRESENTATION page 19."

*Check:* The two numbers it reads are right ($749 Investments in Subsidiaries, $494 Shareholder Dividend). But the detector's crop left out the slide title ("2022 Parent Capital Allocation"), the panel header ("Discretionary Cash – Uses ($1,307)", in $ millions) and the top labels (really "Revolver Repayment $40" and "$24 Ending Cash"). About half the summary guesses at those, wrongly ("Parent Debt Repayments", "$19"), and it never contains the question's words "capital allocation" or "discretionary cash". The weakness starts in the crop and is made worse by the hedging.

Another weak case of the same kind: `indexes/detect_summarize/crops/AES_2022_10K/p0194_0_figure.jpg` is a one-row fragment ("Jordan: (6), 21, 20") that DocLayout-YOLO labelled a figure. The summary is faithful, but with no row header or title it can't say what the numbers are, so it can't be found by meaning.

## 3. D: ColQwen2.5 build

- **Model and settings:** `vidore/colqwen2.5-v0.2`, bf16 on MPS, default processor (≤768 visual tokens per page), batch 2, on the same 200-dpi page renders as every other method. Run with `colqwen build --no-cap --max-total-min 150`. `--max-total-min` is a new hard limit: it stops and keeps the parts if the projected *or* actual total embedding minutes exceed 150.
- **Build time: 129.9 min of embedding** (1,456 pages, 23 parts of 64), plus about 10 s of model load per session.

  | Session | Parts | Embedding | Rate |
  |---|---|---:|---|
  | run 2 | 1–2 | 10.5 min | |
  | run 2b | 3–17 | 92.3 min | 2.7–5.6 s/page for parts 3–16; **35.2 s/page for part 17** |
  | run 2b resume | 18–23 | 27.1 min | 3.9–6.2 s/page |

  Wall time across all sessions, probes included: about 132 min.
- **Without the contention** (part 17 at ~4 s/page) the embedding would have been about 96 min, which is the fair number for D's cost.
- **Index:** 1,096,092 token vectors × 128 dims (753 per page), bf16, **268 MB** in `indexes/colpali/page_embeddings.pt`. `indexes/colpali/parts/` holds the same vectors split per part (another 268 MB) so the build can resume. It's gitignored, and I left it in place because I don't delete files.
- **Query:** 351 ms (open) and 226 ms (company filter). That is encoding the question plus MaxSim against every allowed page on MPS. The company filter is faster because fewer pages are scored.
- **Problems:**
  - **Part 17's slowdown.** I ran `finish_b.sh` while D was building. When B reached its summary-embedding step, both models (Qwen3-VL-Embedding-2B fp16 and ColQwen2.5 3B bf16) were on the GPU in 16 GB of RAM.
    - Part 17 (64 Boeing 10-K pages; part 16, also Boeing, ran at 4.1 s/page) slowed to 35.2 s/page, and swap reached 4 GB.
    - The guard projected 328 min and stopped the build cleanly with its parts saved.
    - I resumed it with nothing else running.
  - No crashes. The `device_map="mps"` load segfault from run 2 stays worked around by loading on CPU first (UPSTREAM_ISSUES.md #11).

## 4. Results

A hit means a returned page is one of the question's evidence pages (right doc + page); doc hit@5 means a gold document is anywhere in the top 5. There are 60 questions: 19 text, 25 table, 16 chart. One question is 1.7 points overall, and 5.3 / 4.0 / 6.3 points within text / table / chart.

### Open corpus (all 13 PDFs, 1,456 pages)

#### Overall

| Method | hit@1 | hit@5 | doc hit@5 | avg query |
|---|---:|---:|---:|---:|
| A: text RAG | 30% | 53% | 92% | 61 ms |
| B: detect + summarize | 18% | 58% | 97% | 50 ms |
| C1: PixelRAG (base) | 23% | 50% | 87% | 83 ms |
| C2: PixelRAG + paper LoRA | 25% | 52% | 83% | 94 ms |
| D: ColQwen2.5 | 33% | 53% | 87% | 351 ms |

#### By question type

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 | text doc@5 | table doc@5 | chart doc@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: text RAG | 16% | 37% | 36% | 64% | 38% | 56% | 95% | 92% | 88% |
| B: detect + summarize | 5% | 37% | 20% | 72% | 31% | 62% | 95% | 96% | 100% |
| C1: PixelRAG (base) | 0% | 26% | 16% | 44% | 62% | 88% | 84% | 80% | 100% |
| C2: PixelRAG + paper LoRA | 0% | 16% | 20% | 48% | 62% | 100% | 74% | 80% | 100% |
| D: ColQwen2.5 | 16% | 47% | 12% | 28% | 88% | 100% | 89% | 76% | 100% |

### Company filter (only the question's company's PDFs)

For AES, J&J and Verizon that means the Q4 2022 deck plus the 2022 10-K (16 chart and 9 FinanceBench questions). For the other 7 companies it is their one filing (35 FinanceBench questions), so doc hit@5 is trivially 100% there.

#### Overall

| Method | hit@1 | hit@5 | doc hit@5 | avg query |
|---|---:|---:|---:|---:|
| A: text RAG | 33% | 58% | 97% | 58 ms |
| B: detect + summarize | 20% | 60% | 100% | 61 ms |
| C1: PixelRAG (base) | 30% | 58% | 97% | 85 ms |
| C2: PixelRAG + paper LoRA | 32% | 65% | 97% | 99 ms |
| D: ColQwen2.5 | 40% | 58% | 97% | 226 ms |

#### By question type

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 | text doc@5 | table doc@5 | chart doc@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A: text RAG | 26% | 47% | 36% | 68% | 38% | 56% | 100% | 100% | 88% |
| B: detect + summarize | 11% | 42% | 20% | 72% | 31% | 62% | 100% | 100% | 100% |
| C1: PixelRAG (base) | 11% | 42% | 24% | 52% | 62% | 88% | 95% | 96% | 100% |
| C2: PixelRAG + paper LoRA | 5% | 37% | 32% | 64% | 62% | 100% | 95% | 96% | 100% |
| D: ColQwen2.5 | 26% | 53% | 20% | 36% | 88% | 100% | 95% | 96% | 100% |

### Cost (same in both settings)

| Method | build time | index size | + stored images/model | API cost |
|---|---:|---:|---:|---:|
| A: text RAG | 16.0 min | 19.8 MB | – | $0.00 |
| B: detect + summarize | 140.7 min | 25.7 MB | 166.8 MB (table/figure crops) | $0.44 |
| C1: PixelRAG (base) | 49.0 min | 5.8 MB | 722.0 MB (200-dpi page JPEGs + 12 MB upstream FAISS file, unused by numpy search) | $0.00 |
| C2: PixelRAG + paper LoRA | 45.3 min | 5.7 MB | 4.0 GB (merged LoRA model copy (page JPEGs shared with C1)) | $0.00 |
| D: ColQwen2.5 | 129.9 min | 268.0 MB | – | $0.00 |

Index size = what search needs (vectors, chunk text, metadata). The next column is what is stored besides that so the method can return an image (page renders or crops) or, for C2, the merged model.
Build time excludes one-off model downloads. Avg query = encode the question + search, model already loaded.
B's build time = A's build + layout detection (47 min on CPU while C1's build was using the machine; ~0.5 s/page, about 12 min, when run alone) + summarizing (Claude API calls, one at a time) + embedding the summaries (on MPS while D's build was also running, so slower than alone). C2's = merging the adapter + embedding (it reuses C1's page renders). D's = embedding time across both runs (run 2 + run 2b), excluding model load; about 34 min of it is one 64-page part that ran ~9x slower while B's summary embedding shared the GPU (see build_stats.json).

### More cuts (counts; from `results/retrieval/*.jsonl`)

| | A | B | C1 | C2 | D |
|---|---:|---:|---:|---:|---:|
| open, 10-K questions (37): hit@1 / hit@5 | 11 / 19 | 5 / 20 | 4 / 13 | 5 / 12 | 5 / 11 |
| open, deck and earnings-release questions (23): hit@1 / hit@5 | 7 / 13 | 6 / 15 | 10 / 17 | 10 / 19 | **15 / 21** |
| company, 10-K questions (37): hit@1 / hit@5 | **12 / 22** | 5 / 21 | 7 / 16 | 7 / 18 | 6 / 14 |
| company, deck and earnings-release questions (23): hit@1 / hit@5 | 8 / 13 | 7 / 15 | 11 / 19 | 12 / 21 | **18 / 21** |
| open, top-1 page from the wrong company (of 60) | 7 | 5 | 12 | 14 | 14 |
| open, whole top 5 from the wrong company (of 60) | 3 | 2 | 6 | 8 | 5 |
| 25 questions on two-document companies: hit@5 open → company | 13 → 14 | 13 → 13 | 16 → 16 | 18 → 18 | 18 → 18 |
| company filter vs open: questions gained at hit@1 / hit@5 (lost: 0 for every method) | 2 / 3 | 1 / 1 | 4 / 5 | 4 / 8 | 4 / 3 |

- **Effect of the question fixes:** only chart_10's results changed, because its wording changed. C1 lost it (rank 4 → not in the top 5) and C2 moved up (rank 3 → 2). A and B still miss it, and D hits it at rank 1. That one question is the whole of C1's drop from 52% to 50% overall (and from 94% to 88% chart hit@5) since run 2. Every other A/C1/C2 result is identical to run 2.
- **The filter can't lose a hit:** it only removes pages, so a gold page can only move up. Zero losses for all five methods confirms the implementation. I also checked that filtering before ranking returns exactly the same lists as ranking everything and dropping other documents afterwards.

Raw results (top 5 per question with scores, `via` and crop for B) are in `results/retrieval/<method>.jsonl` (open corpus) and `results/retrieval/company_filter/<method>.jsonl`. Metrics for both settings are in `results/retrieval_metrics.json` (`open`, `company`, `costs`), and the tables in `results/retrieval_summary.md`.

## 5. Examples (`results/examples/`, open corpus)

- `chart_07.png`: AES's $749M pie label. C1 and C2 hit at rank 1 and D at rank 2 (its top-1 is the 2023 plan slide). A and B rank a 10-K cash-flow schedule first, and both miss the slide in their top 5.
- `fb_00585.png`: Boeing's tax rate. A hits p55 at rank 1. B's top-1 is p24 via a table summary that states the rate but isn't gold (decision 3). C1 and C2 pick a J&J page and D an Amcor page.
- `fb_01028.png`: AmEx geographies. B (via the geographic-operations table summary), C1 and C2 hit p155 at rank 1. A (a subsidiary list) and D (a business overview) miss the gold page in their top 5.
- **New**, `chart_14_first_hit.png` (B's summary made the difference): J&J's largest pharmaceutical area in Q4 2022. B reaches the slide at rank 2 via its donut-chart summary, while A misses it in its top 5 even though the slide's text layer has the numbers. D hits at rank 1, C2 at rank 4, and C1 misses. This image shows each method's first gold page in its top 5 (new `--first-hit` option), because B's win is at rank 2.

## 6. Decisions and problems

**Question fixes (`data/scripts/build_questions.py` → `data/questions.json`)**

1. chart_02 and chart_08 keep type `chart`. A sentence is now appended to their `tag_reason`:
   - chart_02: "The same value also appears in the company's 10-K (VERIZON_2022_10K.pdf, page 102; listed in evidence_pages), so it is chart-only on this slide but not in the corpus."
   - chart_08: the same sentence with "(AES_2022_10K.pdf, pages 166, 167, 218; …)".

   The sentence is generated from `CHART_EXTRA_PAGES` (a new helper, `also_in_10k`), so the page lists can't drift from `evidence_pages`.
2. chart_10's question is now "According to AES's Q4 2022 financial review presentation, how much recourse debt did AES have as of December 31, 2022, and what share of total debt was it?" The answer is unchanged.
3. I diffed the regenerated file against a copy taken before the change: exactly those 3 fields differ.

**Company filter**

4. Company = the filename up to the year (`AES_2022Q4_PRESENTATION` → `AES`). This gives 10 companies, three of them with two documents.
   - A FinanceBench question on J&J, AES or Verizon searches the deck as well as the 10-K (9 questions). That is the same rule as for chart questions: the company's PDFs, not the question's PDF.
   - Every question's evidence pages lie inside its company's PDFs (checked).
5. Every method's `retrieve` takes `docs=None`. When `docs` is set, the method ranks only those documents' items, so this is filtering before ranking, not cutting a list afterwards. No index was rebuilt. For D, MaxSim is computed only for the allowed pages.

**B**

6. **The API key.** `ANTHROPIC_API_KEY` was not set in this session's environment. Following your instructions, I:
   - added `.env` to `.gitignore` (`git check-ignore -v .env` → `.gitignore:2:.env`);
   - created `.env` (mode 600) with a placeholder for you to fill in;
   - checked the key without printing it: the line is present, not the placeholder, 106 characters;
   - had `summarize.py` read `.env` into its own process only if the variable is unset.

   The key was never printed or logged, and `.env` is not committed.
7. Thinking disabled and `max_tokens` raised to 2048 for B (see section 2). The summarizer now stops after 5 consecutive API errors instead of running on, and it records refusals and truncations in `build_stats.json`. Before the live run, I tested it end to end against a fake client.
8. `methods/detect_summarize/finish_b.sh` runs B's remaining steps (dry run → summarize → build → score → list B wins), so they can be rerun as one command.

**D**

9. `--max-total-min 150` turns your 2.5 h limit into a hard stop that is checked after the probe and after every part.
10. **Resuming after the guard stopped it** (decision 4 in the summary): the stop came from contention I had caused. Resumed alone, the projection was 129 min and the build finished at 129.9 min of embedding, under the limit.

**Scoring and bookkeeping**

11. **Query times:** the first B scoring ran while D was building (204 ms average). All five methods were then rescored back to back with nothing else running (about 2 min in total), and only that pass is reported.
12. **`write_build_stats` can now delete a key** (pass `None`). I used it to clear two stale notes:
    - B's "no API key set" note
    - D's run-2 "stopped by the ~90 min time cap" status, now `complete`, with run-2 probe numbers kept under `run2_*` keys and a per-run time breakdown.
13. **`make_examples`:**
    - B is always drawn, and a blue box marks the crop whose summary produced B's page.
    - D is included.
    - New `--first-hit` mode.
    - Long document names now shrink to fit their panel; the first render of `chart_14` had overlapping labels.

**Problems**

14. **I ran B's summary embedding alongside D's build** (section 3). In hindsight they should have run one after the other: on 16 GB the two models together pushed the system into swap. I added a line to the README.
15. **B's crops sometimes lose their context.** The detector's box can leave out the slide title (AES p19, J&J p23) or cut a table down to one row (AES 10-K p194). The summary then can't say what the numbers mean. A fix would be to pass the page title or the full page alongside the crop. I haven't done it, because it changes B.
16. **Disk:** 23 GB free. `indexes/` = 5.4 GB, including D's 268 MB index and its 268 MB of resume parts.

**Upstream issue log**

17. `UPSTREAM_ISSUES.md` lists 11 issues, each with what happens, a minimal repro and a suggested fix. Nothing is filed.
    - The 8 you listed:
      - PixelRAG single-file `source.path`
      - missing serve dependencies
      - `articles.json`/`tiles` default path
      - macOS faiss/torch OpenMP crash
      - `--peft-adapter` silent no-op
      - no adapter option in index build
      - request-id log filter `KeyError`
      - FinanceBench README field names (with the missing LICENSE file)
    - 3 more:
      - `serve --device` has no `mps`
      - `embed_cpu` computes LM-head logits it never uses (the run-2 memory blow-up)
      - transformers/colpali-engine `device_map="mps"` segfault
    - New detail for #5: PixelRAG's own CUDA embedder (`pixelrag_embed/embed.py`) already remaps the adapter keys correctly. So the fix for `serve --peft-adapter` already exists in the repo; it just isn't used there.
    - Also a short "not bugs, but worth raising" list: the 875-px page clamp, positional `article_id`, and the FAISS k-means warning.
