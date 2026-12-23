# pixel_vs_parse — Step 3: answer generation and scoring

**Status: complete.** Contents:
- Part 1: the fb_00585 fix, method E, and the retrieval rescore in both settings.
- Every method answered all 60 questions in the company-filter setting: A, B, C1, C2, D, E and ORACLE, 420 answers in all.
- Every answer is judged.
- Total API cost: $16.59 of the $25 cap.

The run went in two sessions. The first stopped at 259 answers when the API account ran out of credit. After you added credit, `eval/finish_step3.sh` finished the rest from the cache, so none of the first 252 calls was paid for twice.

Machine: Apple M5, 16 GB RAM, macOS 27.0. Retrieval ran in process on MPS: no `pixelrag serve`, no `KMP_DUPLICATE_LIB_OK`. Only one GPU job ran at a time.

## 1. Summary

**Headline: answer accuracy, company filter.** Each method's reader sees its own top 5; ORACLE sees the gold pages. 60 questions, judged by claude-sonnet-5-6.

| Method | correct | partial | wrong | not found | retrieval hit@5 |
|---|---:|---:|---:|---:|---:|
| A: text RAG | 65% (39) | 2% (1) | 2% (1) | 32% (19) | 58% (35) |
| B: detect + summarize | 67% (40) | 3% (2) | 2% (1) | 28% (17) | 60% (36) |
| C1: PixelRAG (base) | 68% (41) | 3% (2) | 2% (1) | 27% (16) | 58% (35) |
| C2: PixelRAG + paper LoRA | **80% (48)** | 2% (1) | **0% (0)** | **18% (11)** | 65% (39) |
| D: ColQwen2.5 | 72% (43) | 2% (1) | 2% (1) | 25% (15) | 60% (36) |
| E: hybrid, RRF of B + C2 | 75% (45) | 3% (2) | 2% (1) | 20% (12) | 65% (39) |
| ORACLE: gold pages | 98% (59) | 0% (0) | 2% (1) | 0% (0) | (gold pages) |

**The main story**
- **C2 is the most accurate method: 80% correct.** Next come E (75%), D (72%), C1 (68%), B (67%) and A (65%).
  - Given the gold pages, the same reader gets 59 of 60 right (ORACLE), and its one miss comes from how the gold answer calculates the ratio (section 5).
  - So almost everything lost is lost at retrieval, not by the reader.
- **Methods fail by saying NOT FOUND, not by guessing.**
  - The six retrieval methods gave 360 answers, and only 5 are WRONG. Four of those 5 are on one question (fb_01911).
  - NOT FOUND runs from 18% to 32%.
  - When a gold page is in its context, a method is right 86–100% of the time.
- **The type split from retrieval carries through to the answers.**
  - Charts: C2 and D get 16/16, while A gets 8 and B 7. Text methods say NOT FOUND there, because chart values aren't in the text layer.
  - Tables reverse it: B is best with 22/25, then E (20) and A and C2 (19 each); D is worst (14).
  - Text questions: C2 and D get 13/19, A 12.
- **E (the hybrid) beats B by 5 but trails C2 by 3.**
  - Fusion drops pages that only one of its two inputs found (fb_10420, chart_06, chart_13).
  - No question has E right when both B and C2 are wrong.
- **The judge holds up.**
  - I agree with all 15 random samples and with its side on all 37 cases where it disagrees with the numeric check.
  - It made one inconsistent call, fb_01911 (decision 1).

**What you need to decide**
1. **fb_01911 (MGM interest coverage) was judged inconsistently.** Five methods give the same answer: "about −3.25x, Adjusted EBIT is negative, interest not covered". The gold answer is "As adjusted EBIT is negative, coverage ratio is zero".
   - The judge marked B's, C2's and ORACLE's versions CORRECT and A's and E's WRONG.
   - The tables above use the judge's labels unchanged.
   - If all five count as CORRECT: A 40 (67%), E 46 (77%).
   - If all five count as WRONG: B 39 (65%), C2 47 (78%), ORACLE 58 (97%).
   - Either way the ranking stays the same, except that A and B (one question apart) end up tied.
   - **My recommendation: count them CORRECT.** The substance matches the gold; "zero" is just the gold's convention of setting a negative ratio to zero. I'd record that in a small override file that the scoring script applies, and re-scoring is free.
2. **The evidence pages are probably incomplete for 4 questions.** Some methods answer correctly without any listed evidence page in context:
   - all six retrieval methods on fb_00720, fb_00723 and fb_00956;
   - five of them on fb_01148.

   The pages they cite (e.g. the J&J Q4 deck p21 for fb_00956) seem to state the answer too, as Boeing p24 did for fb_00585. If so, retrieval hit rates are understated for every method. Want me to check those pages next run and add them through `build_questions.py`? That changes retrieval scores only; answers and labels stay the same.
3. **Optional: answers on the open corpus too.** This run used the company filter only, as the brief asked. Running the open corpus with the same reader and judge would cost about $15. It would show in answer terms what failing to tell companies apart costs; the retrieval numbers are in section 2.

## 2. Part 1: changes and updated retrieval

### Hand check
You checked all 16 chart questions and the 5 flagged tags and found them correct, so nothing needed fixing. I reran `build_questions.py` anyway, and `data/questions.json` came out byte-identical.

### fb_00585: Boeing 10-K p24 added as evidence
- **How:** through `data/scripts/build_questions.py`, with a new `FB_EXTRA_PAGES = {"financebench_id_00585": [24]}`. The only change to `questions.json` is fb_00585 `evidence_pages [55] -> [55, 24]`. The gold answer is unchanged.
- **Effect on scores:**
  - B: its top-1 is p24 in both settings, so hit@1 +1 in both (open 18% → 20%, company 20% → 22%).
  - D, company filter: its top-1 is p24, so hit@1 40% → 42% and hit@5 58% → 60%.
  - C2, company filter: its first gold page moves from rank 4 to 3. The counts don't change.
  - A and C1: no change.
- **Correction to REPORT_STEP2B.md (decision 3):** "no other method has p24 in its top 5" was true only for the open corpus. With the company filter, D's rank 1 and C2's rank 3 are p24.

### Method E: hybrid of B and C2 (`methods/hybrid/hybrid.py`)
- **Scoring:** Reciprocal Rank Fusion with k = 60 over B's top 20 and C2's top 20 pages. A page's score is the sum of 1/(60 + rank) over the lists it appears in.
- **No new index and no tuning.** Both B and C2 rank pages, with one entry per page.
- **Ties** are broken by best single rank, then by B's rank; the rule was fixed before scoring. Rank-1 ties happened 3 times (open) and 4 times (company).
- **Where the rankings come from:** `eval/score_retrieval.py` now stores every method's top-20 ranking. E is fused from those stored rankings, without loading models. E's query time = B's + C2's + the fusion.
- **What fusion does:**
  - E's rank-1 page is in both B's and C2's top 20 for all 60 questions.
  - Fusion rewards agreement, and that costs pages only one method found. Open corpus: E has 34 hits@5, against 44 questions where B's or C2's top 5 had a gold page. Company filter: 39 against 46.
  - Only one E hit@5 was in neither B's nor C2's top 5: fb_01964 (open).

### Rescore notes
- **A, B, C1 and C2:** their top-5 lists are identical to run 2b, apart from the fb_00585 ranks above.
- **D's top 5 changed order** for 3 questions (open) and 2 (company), with no hit changed. Cause: exact bf16 score ties, which `torch.topk` orders differently for k = 20 than for k = 5.
- **Query times differ from run 2b**, e.g. D 154 ms now against 351 ms then. They depend on machine load.

### Retrieval: headline, both settings (60 questions, k = 5; counts in brackets)

| Method | open hit@1 | open hit@5 | company hit@1 | company hit@5 |
|---|---:|---:|---:|---:|
| A: text RAG | 30% (18) | 53% (32) | 33% (20) | 58% (35) |
| B: detect + summarize | 20% (12) | **58% (35)** | 22% (13) | 60% (36) |
| C1: PixelRAG (base) | 23% (14) | 50% (30) | 30% (18) | 58% (35) |
| C2: PixelRAG + paper LoRA | 25% (15) | 52% (31) | 32% (19) | **65% (39)** |
| D: ColQwen2.5 | **33% (20)** | 53% (32) | **42% (25)** | 60% (36) |
| E: hybrid, RRF of B + C2 | 30% (18) | 57% (34) | 32% (19) | **65% (39)** |

### Open corpus (all 13 PDFs)

| Method | hit@1 | hit@5 | doc hit@5 | avg query |
|---|---:|---:|---:|---:|
| A: text RAG | 30% | 53% | 92% | 47 ms |
| B: detect + summarize | 20% | 58% | 97% | 47 ms |
| C1: PixelRAG (base) | 23% | 50% | 87% | 71 ms |
| C2: PixelRAG + paper LoRA | 25% | 52% | 83% | 72 ms |
| D: ColQwen2.5 | 33% | 53% | 87% | 154 ms |
| E: hybrid, RRF of B + C2 | 30% | 57% | 93% | 119 ms |

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 |
|---|---:|---:|---:|---:|---:|---:|
| A: text RAG | 16% | 37% | 36% | 64% | 38% | 56% |
| B: detect + summarize | 5% | 37% | 24% | 72% | 31% | 62% |
| C1: PixelRAG (base) | 0% | 26% | 16% | 44% | 62% | 88% |
| C2: PixelRAG + paper LoRA | 0% | 16% | 20% | 48% | 62% | 100% |
| D: ColQwen2.5 | 16% | 47% | 12% | 28% | 88% | 100% |
| E: hybrid, RRF of B + C2 | 5% | 21% | 36% | 64% | 50% | 88% |

### Company filter (only the question's company's PDFs)

| Method | hit@1 | hit@5 | doc hit@5 | avg query |
|---|---:|---:|---:|---:|
| A: text RAG | 33% | 58% | 97% | 47 ms |
| B: detect + summarize | 22% | 60% | 100% | 48 ms |
| C1: PixelRAG (base) | 30% | 58% | 97% | 71 ms |
| C2: PixelRAG + paper LoRA | 32% | 65% | 97% | 72 ms |
| D: ColQwen2.5 | 42% | 60% | 97% | 112 ms |
| E: hybrid, RRF of B + C2 | 32% | 65% | 100% | 120 ms |

| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 |
|---|---:|---:|---:|---:|---:|---:|
| A: text RAG | 26% | 47% | 36% | 68% | 38% | 56% |
| B: detect + summarize | 11% | 42% | 24% | 72% | 31% | 62% |
| C1: PixelRAG (base) | 11% | 42% | 24% | 52% | 62% | 88% |
| C2: PixelRAG + paper LoRA | 5% | 37% | 32% | 64% | 62% | 100% |
| D: ColQwen2.5 | 26% | 53% | 24% | 40% | 88% | 100% |
| E: hybrid, RRF of B + C2 | 11% | 32% | 36% | **76%** | 50% | 88% |

Full retrieval tables and build costs are in `results/retrieval_summary.md`. E has no build. Its index is B's + C2's (31.4 MB).

## 3. Answer accuracy (company-filter setting)

### How the answers were made
- **Reader:** `claude-sonnet-5-6` at effort medium, with no temperature (the model rejects it; you approved relying on the cache instead).
  - It gets the same system prompt for every method and is never told the method.
  - Context items are labelled only "[Item i] <document>, page N".
- **System prompt (verbatim):**
  > You answer questions about companies' financial documents (annual reports, earnings presentations and earnings releases).
  > Use only the context in the user's message. Do not use outside knowledge.
  > Reply in exactly this format:
  > Answer: <a short answer, with units>
  > Source: <document file name>, page <number> (list each page you used)
  > If the context does not contain what is needed to answer the question, reply with exactly:
  > NOT FOUND
- **Context:** each method's top 5 under the company filter.
  - A: each page's full text layer.
  - B: for a text-chunk hit, the full page text; for a summary hit, the crop image plus its summary. That is 123 text items and 177 crop + summary items in all.
  - C1, C2, D: the 200-dpi page renders.
  - E: each page as image plus text layer.
  - ORACLE: the gold evidence pages as image plus text layer: 1 page for 51 questions, 2 for 7, 3 for 1 and 4 for 1.
- **Images** are sent at their stored 200 dpi. The API downscales them to its limit (about 4,760 tokens per page).

### Overall: see the headline table in section 1

### By question type: % correct (count)

| Method | text (19) | table (25) | chart (16) |
|---|---:|---:|---:|
| A: text RAG | 63% (12) | 76% (19) | 50% (8) |
| B: detect + summarize | 58% (11) | **88% (22)** | 44% (7) |
| C1: PixelRAG (base) | 58% (11) | 64% (16) | 88% (14) |
| C2: PixelRAG + paper LoRA | **68% (13)** | 76% (19) | **100% (16)** |
| D: ColQwen2.5 | **68% (13)** | 56% (14) | **100% (16)** |
| E: hybrid, RRF of B + C2 | 58% (11) | 80% (20) | 88% (14) |
| ORACLE: gold pages | 100% (19) | 96% (24) | 100% (16) |

### All labels by type: correct / partial / wrong / not found

| Method | all (60) | text (19) | table (25) | chart (16) |
|---|---|---|---|---|
| A | 39 / 1 / 1 / 19 | 12 / 1 / 0 / 6 | 19 / 0 / 1 / 5 | 8 / 0 / 0 / 8 |
| B | 40 / 2 / 1 / 17 | 11 / 0 / 0 / 8 | 22 / 1 / 0 / 2 | 7 / 1 / 1 / 7 |
| C1 | 41 / 2 / 1 / 16 | 11 / 2 / 0 / 6 | 16 / 0 / 1 / 8 | 14 / 0 / 0 / 2 |
| C2 | 48 / 1 / 0 / 11 | 13 / 1 / 0 / 5 | 19 / 0 / 0 / 6 | 16 / 0 / 0 / 0 |
| D | 43 / 1 / 1 / 15 | 13 / 0 / 0 / 6 | 14 / 1 / 1 / 9 | 16 / 0 / 0 / 0 |
| E | 45 / 2 / 1 / 12 | 11 / 2 / 0 / 6 | 20 / 0 / 1 / 4 | 14 / 0 / 0 / 2 |
| ORACLE | 59 / 0 / 1 / 0 | 19 / 0 / 0 / 0 | 24 / 0 / 1 / 0 | 16 / 0 / 0 / 0 |

### Lost to retrieval vs lost to the reader
"Gold in context" means at least one evidence page was in the method's top 5.

| Method | gold in context | correct when it is | gold not in context | correct anyway (another valid page) |
|---|---:|---:|---:|---:|
| A: text RAG | 35 | 33 (94%) | 25 | 6 |
| B: detect + summarize | 36 | 31 (86%) | 24 | 9 |
| C1: PixelRAG (base) | 35 | 34 (97%) | 25 | 7 |
| C2: PixelRAG + paper LoRA | 39 | **39 (100%)** | 21 | 9 |
| D: ColQwen2.5 | 36 | 35 (97%) | 24 | 8 |
| E: hybrid, RRF of B + C2 | 39 | 37 (95%) | 21 | 8 |
| ORACLE | 60 | 59 (98%) | – | – |

- **With a gold page in hand, the reader rarely fails.**
  - Every failure of that kind:
    - A: chart_05, where the slide's text layer has no chart values.
    - B: 4 NOT FOUND (fb_00605, chart_02, chart_05, chart_15), where the gold page arrived only as text or as a crop + summary, never as the full page image; and fb_00799, PARTIAL on a narrower quick-ratio formula.
    - E: fb_00711, which needs two pages. E had the income statement (p47) but not the balance sheet; B got the inventory figure from crops of other pages.
    - fb_01911 for A, C1, D and E, plus ORACLE's fb_00540 (section 5).
  - B loses the most here: summaries find the right page but hand the reader only part of it.
- **The rest of each method's gap to ORACLE is retrieval.** When no gold page is retrieved, the reader nearly always says NOT FOUND. Where a method still gets it right, the answer comes from a page that also states it.
- **Correct although retrieval missed every listed evidence page:**
  - A (6): fb_10420, fb_01148, fb_00723, fb_00720, fb_01290, fb_00956
  - B (9): fb_01319, fb_10420, fb_01148, fb_00757, fb_00723, fb_00720, fb_01290, fb_00956, fb_00215
  - C1 (7): fb_00995, fb_00563, fb_00723, fb_00720, fb_01351, fb_00464, fb_00956
  - C2 (9): fb_01148, fb_00995, fb_00757, fb_00723, fb_00720, fb_01351, fb_01290, fb_00464, fb_00956
  - D (8): fb_01148, fb_00684, fb_00995, fb_00723, fb_00720, fb_01964, fb_00956, fb_00382
  - E (8): fb_01319, fb_01148, fb_00995, fb_00757, fb_00723, fb_00720, fb_00464, fb_00956
  - ORACLE: n/a.

  fb_00720, fb_00723 and fb_00956 appear for all six methods, and fb_01148 for five (decision 2).
- **No retrieval method answers 4 questions:** fb_00540, fb_01079, fb_01091 and fb_00606. ORACLE gets 3 of them right. The fourth, fb_00540, is the convention case in section 5.

## 4. Wrong vs not found

| Method | WRONG | the WRONG answers | NOT FOUND | NOT FOUND: text / table / chart | NOT FOUND with gold in context | PARTIAL |
|---|---:|---|---:|---|---:|---:|
| A: text RAG | 1 | fb_01911: −3.25x (disputed, decision 1) | 19 | 6 / 5 / 8 | 1 | 1 |
| B: detect + summarize | 1 | chart_07: $1,236M for $749M | 17 | 8 / 2 / 7 | 4 | 2 |
| C1: PixelRAG (base) | 1 | fb_01911: 0.03x (rent left in, so EBIT turns positive) | 16 | 6 / 8 / 2 | 0 | 2 |
| C2: PixelRAG + paper LoRA | **0** | – | **11** | 5 / 6 / 0 | 0 | 1 |
| D: ColQwen2.5 | 1 | fb_01911: 0.03x (same as C1) | 15 | 6 / 9 / 0 | 0 | 1 |
| E: hybrid, RRF of B + C2 | 1 | fb_01911: −3.25x (disputed, decision 1) | 12 | 6 / 4 / 2 | 1 | 2 |
| ORACLE | 1 | fb_00540: 12.1x for 9.5x (formula convention, section 5) | 0 | – | – | 0 |

- **Confident wrong answers are rare.** Over the six retrieval methods, 5 answers in 360 are WRONG:
  - 4 are on fb_01911, which needs an "Adjusted EBIT" the release doesn't report, so every method derives its own;
  - the fifth is B's chart_07: a cash-flow schedule's $1,236M offered for a figure that exists only as a pie-chart label.
- **C2 never gives a wrong answer and has the fewest NOT FOUNDs (11).** D and C2 never say NOT FOUND on a chart. A and B do it on half the charts.
- **B says NOT FOUND least on tables (2 of 25),** because its table summaries pull the right tables up. D does so most (9).
- **NOT FOUND almost always means the gold page wasn't retrieved.** It happened with a gold page in context only 6 times: 1 for A, 4 for B, 1 for E.

## 5. Judge check

**Setup:**
- **Judge:** `claude-sonnet-5-6` at effort medium, with no temperature. Its output is forced into JSON `{reason, label}`.
- **What it sees:** the question, the gold answer, and the reader's answer with its Source line removed. Never the method, the context or the pages.
- **Equivalence rules in its prompt:**
  - rounding to the stated precision;
  - unit changes;
  - sign conventions when the magnitude matches, e.g. (0.6)% vs 0.62%;
  - wording.

  It also ignores gold-answer working that the question didn't ask for, and uses no outside knowledge.
- **Volume:** 420 answers need 289 unique judge calls, because identical (question, answer) pairs share one call. All 289 ended normally (`end_turn`), and every label parsed. None needed a retry: failed attempts are billed but never cached, and the billed spend equals the cached spend.

### 15 random judged answers (seed 0, across all methods)
Answers are shortened here; the full text is in `results/answer_summary.md` and `results/answers/judged_<M>.jsonl`.

| # | Method | Question | Gold | Answer (shortened) | Judge | My read |
|---:|---|---|---|---|---|---|
| 1 | C2 | fb_00720: What drove gross margin change as of the FY2022 for American Express? If gross margin is not a useful metric for a company like this, then please … | Performance is not measured through gross margin | Gross margin is not a useful metric for American Express. It is a payments, card-issuing and lending business, and its results are presented as revenues net of interest … | CORRECT | agree |
| 2 | ORACLE | fb_00464: Is Boeing's business subject to cyclicality? | Yes, Boeing's business is subject to cyclicality due to its exposure to the airline industry which is a cyclical … | Yes. Boeing says it depends heavily on commercial airlines, and that the airline industry has historically been cyclical and very competitive, with significant profit … | CORRECT | agree |
| 3 | C2 | fb_01911: What was MGM's interest coverage ratio using FY2022 Adjusted EBIT as the numerator and annual Interest Expense as the denominator? | As adjusted EBIT is negative, coverage ratio is zero | About -3.25x, meaning earnings did not cover interest. This assumes Adjusted EBIT, which is not reported, equals Adjusted EBITDAR less D&A and rent: $3,497,254K - … | CORRECT | agree, but the same answer is WRONG for A and E (below) |
| 4 | A | fb_01981: Was American Express able to retain card members during 2022? | Yes | NOT FOUND | NOT_FOUND | agree |
| 5 | C1 | fb_00563: From FY21 to FY22, excluding Embedded, in which AMD reporting segment did sales proportionally increase the most? | Data Center | Data Center, with revenue up 64% from FY21 to FY22 (versus Gaming up 21% and Client down 10%) | CORRECT | agree |
| 6 | D | fb_00685: Are Best Buy's gross margins historically consistent (not fluctuating more than roughly 2% each year)? If gross margins are not a relevant metric for … | Yes, the margins have been consistent, there has been a minor decline of 1.1% in gross margins between FY2022 and … | NOT FOUND | NOT_FOUND | agree |
| 7 | D | fb_00995: What are the major products and services that AMD sells as of FY22? | AMD sells server microprocessors (CPUs) and graphics processing units (GPUs), data processing units (DPUs), Field … | As of FY22, AMD sells: - Processors and graphics: x86 CPUs and GPUs (standalone or incorporated into APUs), chipsets, data center and professional GPUs, and embedded … | CORRECT | agree |
| 8 | C2 | fb_01290: Who are the primary customers of Boeing as of FY2022? | Boeing's primary customers as of FY2022 are a limited number of commercial airlines and the US government. The US … | The pages provided point to two main groups: the U.S. government (89% of Boeing Defense, Space & Security (BDS) revenue in FY2022, including foreign military sales) and … | CORRECT | agree |
| 9 | ORACLE | fb_00216: Does Verizon have a reasonably healthy liquidity profile based on its quick ratio for FY 2022? If the quick ratio is not relevant to measure … | No. The quick ratio was approximately 0.54 for Verizon. It indicated that Verizon does not have a healthy liquidity … | No. Verizon's liquidity looks weak on this measure, with an FY 2022 quick ratio of about 0.54x: (cash $2,605M + net receivables $24,506M) / current liabilities $50,171M. … | CORRECT | agree |
| 10 | C1 | fb_01911: What was MGM's interest coverage ratio using FY2022 Adjusted EBIT as the numerator and annual Interest Expense as the denominator? | As adjusted EBIT is negative, coverage ratio is zero | About 0.03x, taking Adjusted EBIT as Adjusted EBITDAR less depreciation and amortization: ($3,497,254K − $3,482,050K) = $15,204K, divided by $594,954K interest expense. … | WRONG | agree: positive EBIT (rent left in), wrong sign |
| 11 | D | fb_01079: What are major acquisitions that AMCOR has done in FY2023, FY2022 and FY2021? | Amcor completed these acquisitions during FY2023: -100% equity interest of a flexibles manufacturing company in the … | NOT FOUND | NOT_FOUND | agree |
| 12 | C2 | fb_00799: Has AMCOR's quick ratio improved or declined between FY2023 and FY2022? If the quick ratio is not something that a financial analyst would ask about … | The quick ratio has slightly improved from 0.67 times to 0.69 times between FY 2023 and FY 2022.(3.4% jump) | Improved slightly, from about 0.67x in FY2022 to 0.69x in FY2023, calculated as (current assets − inventories) ÷ current liabilities. It remains below 1.0x. The stricter … | CORRECT | agree |
| 13 | D | chart_15: What were Johnson & Johnson MedTech's worldwide Vision sales in Q4 2022 (in $ millions)? | $1,145 million | $1,145 million | CORRECT | agree |
| 14 | B | chart_08: As of December 31, 2022, how much of AES's recourse debt matures in 2025 (in $ millions)? | $900 million | $900 million | CORRECT | agree |
| 15 | D | fb_01351: How much has the effective tax rate of American Express changed between FY2021 and FY2022? | The effective tax rate for American Express has changed/dropped from 24.6% in FY 2021 to 21.6% in FY 2022. | The effective tax rate decreased by 3.0 percentage points, from 24.6% in FY2021 to 21.6% in FY2022. | CORRECT | agree |

I agree with all 15 labels.

### Every judge vs numeric disagreement (37)
A disagreement is any of these:
- the numbers match but the judge says WRONG, PARTIAL or NOT_FOUND;
- no gold number appears but the judge says CORRECT or PARTIAL;
- the reader said NOT FOUND but the judge gave another label;
- the judge says NOT_FOUND for an answer that isn't a NOT FOUND reply.

There were 37. In every one I side with the judge:
- **27 CORRECT where the numeric check sees no match.** The gold answer carries numbers the question didn't ask for: an assets-to-revenue ratio behind a yes/no "capital intensive?", a 90% share behind "which region", a date note ("12 months ended January 28"), or "COVID-19". Or it states a conclusion that the answer reaches with other figures.
- **6 PARTIAL.** Right direction or a "yes" with the key figure missing or computed differently. Three of these the numeric check calls a "match" only because the aircraft model numbers 737/787 count as numbers.
- **4 NOT_FOUND on answers that hedge.** They give some figures but say their pages lack what the question asks (the acquisition names for fb_01079, the drivers for fb_00669).

| # | Method | id | Type | Judge | Numeric | Gold numbers | Answer numbers (shortened) | What happened |
|---:|---|---|---|---|---|---|---|---|
| 1 | A | fb_01079 | text | NOT_FOUND | none | -100%, - 100% | $121 million | gives the $121M total but says its pages do not name the acquisitions, which is what was asked |
| 2 | A | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $95 million, $776 million | both say "No"; the answer shows a 0.9-point decline (19.4% → 18.5%), the gold says 0.8 |
| 3 | A | fb_00757 | text | PARTIAL | none | 16% | 10 | says "yes" but without the 16% single-customer figure |
| 4 | A | fb_01290 | text | CORRECT | none | 40% | $25,867 million, $23,162 million | the gold's 40% is supporting detail; the answer names both customer groups |
| 5 | A | fb_00956 | text | CORRECT | none | 1.3% | 1.2%, $93,775 million, $94,943 million, 14.1%, $20,878 … | answer: sales grew 1.2% (gold 1.3%); both conclude "not high growth" |
| 6 | A | fb_00382 | table | CORRECT | none | 90% | $3,142 million, $3.1 billion, $1,295 million, $203 million | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 7 | A | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |
| 8 | B | fb_00799 | table | PARTIAL | none | 0.67 times, 0.69 times, 3.4% | 0.53x, 0.57x, $2,710M, $5,103M, $2,564M, $4,476M, 1.0x | right direction (improved) on a narrower formula: 0.53x → 0.57x, not 0.67x → 0.69x |
| 9 | B | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, $2,732M, $12,861M, 19.4%, 18.5%, $2,820M, $2,725M, … | both say "No"; the answer shows a 0.9-point decline (19.4% → 18.5%), the gold says 0.8 |
| 10 | B | fb_01290 | text | CORRECT | none | 40% | 89%, ($23,162 million, 33%, ($17,611 million, $9,560 … | the gold's 40% is supporting detail; the answer names both customer groups |
| 11 | B | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.1 billion | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 12 | B | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |
| 13 | C1 | fb_01079 | text | NOT_FOUND | none | -100%, - 100% | $121 million | gives the $121M total but says its pages do not name the acquisitions, which is what was asked |
| 14 | C1 | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $95 million, $150 million, $776 million | both say "No"; the answer shows a 0.9-point decline (19.4% → 18.5%), the gold says 0.8 |
| 15 | C1 | fb_00494 | text | PARTIAL | match | 737, 787 | 737, 31, 9, 3, 767, 3, 777, 747, 787 | the numeric "match" is just the model numbers 737/787; the answer misses the 777X and 787 increases |
| 16 | C1 | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.1 billion | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 17 | C1 | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, ($136,835 million, 62%, ($37,141 … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |
| 18 | C2 | fb_01079 | text | NOT_FOUND | none | -100%, - 100% | $121 million | gives the $121M total but says its pages do not name the acquisitions, which is what was asked |
| 19 | C2 | fb_01290 | text | CORRECT | none | 40% | (89%, $25,867 million | the gold's 40% is supporting detail; the answer names both customer groups |
| 20 | C2 | fb_00494 | text | PARTIAL | match | 737, 787 | 737, 31, 9, 747, 3, 767, 3, 777, 787 | the numeric "match" is just the model numbers 737/787; the answer misses the 777X and 787 increases |
| 21 | C2 | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.14 billion, $1,294,630 thousand, … | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 22 | C2 | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |
| 23 | D | fb_01290 | text | CORRECT | none | 40% | 41% | the gold's 40% is supporting detail; the answer names both customer groups |
| 24 | D | fb_00669 | text | NOT_FOUND | none | 19 | 68.2%, 67.3%, 0.9, 4.1%, 1.3%, 0.1%, $63,920 million, … | the gold "number" is the 19 in COVID-19; the answer gives the size of the decline and says its pages do not give the drivers |
| 25 | D | fb_00382 | table | CORRECT | none | 90% | $3.14 billion, ($3,142,308 thousand, $1.3 billion, $203 … | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 26 | D | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |
| 27 | E | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $95 million, $2,820 million, $2,725 … | both say "No"; the answer shows a 0.9-point decline (19.4% → 18.5%), the gold says 0.8 |
| 28 | E | fb_01290 | text | PARTIAL | none | 40% | 89%, $23,162 million, $25,867 million, ($13,567 million, … | names the US government but not airlines as the other group |
| 29 | E | fb_00494 | text | PARTIAL | match | 737, 787 | 737, 31, 9, 747, 767, (3, 777, (3, 787 | the numeric "match" is just the model numbers 737/787; the answer misses the 777X and 787 increases |
| 30 | E | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.1 billion | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 31 | E | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23,087 million, 16.9%, $136,835 million, 62%, $37,141 … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |
| 32 | ORACLE | fb_01079 | text | CORRECT | none | -100%, - 100% | $59 million, $60 million, $45 million | the gold numbers are "100% equity interest"; the answer names all three acquisitions |
| 33 | ORACLE | fb_00684 | table | CORRECT | none | 0.8% | 21.2%, 19.4%, 18.5%, $2,820 million, $2,725 million, … | both say "No"; the answer shows a 0.9-point decline (19.4% → 18.5%), the gold says 0.8 |
| 34 | ORACLE | fb_00382 | table | CORRECT | none | 90% | $3,142,308 thousand, $3.14 billion | asks which region. Both say Las Vegas Strip; the gold adds its ~90% share |
| 35 | ORACLE | fb_00601 | text | CORRECT | none | 12, 28 | 23.9%, 23.5% | the gold "numbers" are its date note (12 months, January 28); the drivers match |
| 36 | ORACLE | fb_00606 | text | CORRECT | none | 12, 28 |  | the gold "numbers" are its date note; the answer says "increased", matching |
| 37 | ORACLE | fb_00215 | table | CORRECT | none | 2.774729, $2.77, $1 | $23.1 billion, 16.9%, $136,835 million, $107,434 million, … | yes/no question ("capital intensive?"). Both say yes; the answer uses capex/revenue 16.9%, the gold assets/revenue 2.77 |

### Two judge findings the numeric check can't catch
- **Inconsistency on fb_01911 (decision 1).**
  - The judge gave the same substantive answer (Adjusted EBIT negative, about −3.25x) different labels: CORRECT for B, C2 and ORACLE, WRONG for A and E.
  - It has no temperature setting, so a borderline call can go either way. The cache fixes each call, so reruns don't flip it, but the call itself is arbitrary.
  - To find any others, I compared labels across methods for every question. On every other question, different labels go with substantively different answers: B's narrower quick ratio, D listing countries instead of regions, E not naming airlines, the C answers missing the 777X/787 increases.
- **ORACLE's one miss is a convention in the gold.**
  - fb_00540 asks for AES's inventory turnover. The gold's 9.5x is cost of sales over year-end inventory ($10,069M / $1,055M). ORACLE used average inventory: $10,069M / $829.5M = 12.1x.
  - The J&J inventory-turnover question (fb_00711) uses average inventory in its gold (2.7x), so the two gold answers use different conventions.
  - I left the label as WRONG.

## 6. Cost and time

**Total for run 3: $16.59 of the $25 cap.**
- **Reader: $15.60** for 413 unique calls: 7,334,925 input and 92,910 output tokens. 420 answers needed only 413 calls because contexts are identical for A and B on 5 questions and for C1 and C2 on 2.
- **Judge: $0.99** for 289 unique calls: 284,268 input and 42,259 output tokens.
- **Pilot overspend:** two identical pilot requests ran at the same time and were both paid, about $0.009, which is not in the totals above.
- **Against the estimates:**
  - Reader input came in at 1.5% under the dry run (7,447,618). Two causes: the dry run counted the 7 shared calls twice (about 77k tokens), and the rest is the estimate's known +0.5% margin.
  - The judge cost half the estimated ~$2.
  - B's summaries ($0.44, run 2b) are not part of run 3.
- **Time:**
  - Pilot: 13 s.
  - First session: 215 s, stopped by the credit error at 252 calls.
  - Finishing session: 186 s. That is 112 s for the 161 missing reader calls, then the judge and scoring, all at 6 workers.
  - Median call: reader 3.5 s, judge 1.2 s.
- **Determinism:** every call is cached under `indexes/llm_cache/`, so rerunning `eval/finish_step3.sh` costs nothing and reproduces every answer and label exactly.

| Method | avg input tokens | avg output tokens | avg seconds | reader cost (60 questions) | per correct answer | judge cost |
|---|---:|---:|---:|---:|---:|---:|
| A: text RAG | 5,739 | 263 | 2.3 | $0.85 | $0.022 | $0.19 |
| B: detect + summarize | 9,083 | 273 | 2.7 | $1.25 | $0.031 | $0.20 |
| C1: PixelRAG (base) | 24,167 | 207 | 4.4 | $3.02 | $0.074 | $0.19 |
| C2: PixelRAG + paper LoRA | 24,166 | 213 | 4.4 | $3.03 | $0.063 | $0.19 |
| D: ColQwen2.5 | 24,165 | 189 | 5.3 | $3.01 | $0.070 | $0.19 |
| E: hybrid, RRF of B + C2 | 28,973 | 214 | 4.7 | $3.60 | $0.080 | $0.19 |
| ORACLE | 7,193 | 213 | 2.3 | $0.99 | $0.017 | $0.19 |

**Average reader cost per question.** These are each method's own calls, counting a shared call in full for each method, i.e. what the method would cost run alone:
- A: text RAG: $0.014 per question
- B: detect + summarize: $0.021 per question
- C1: PixelRAG (base): $0.050 per question
- C2: PixelRAG + paper LoRA: $0.050 per question
- D: ColQwen2.5: $0.050 per question
- E: hybrid, RRF of B + C2: $0.060 per question
- ORACLE: $0.017 per question

Pixel contexts cost about 3.6× text contexts because five page images are about 24k tokens. C2's 15-point accuracy gain over A (80% vs 65%) costs about $0.036 more per question.

## 7. Examples

The files are in `results/examples/`. Each shows every method's context, answer, cited source and judge label.
- **`answer_chart_03.md` (chart: pixels right, text not found).** AES's energy-storage share of the 12.2 GW backlog, 22%, is a label inside a slide chart. C1, C2, D and E retrieve the slide and answer 22%. A and B never get it into their top 5 and say NOT FOUND.
- **`answer_fb_10420.md` (table: text right, pixels not found).** AES's ROA is −0.02. A and B compute it from 10-K p84, a non-gold page with both net loss and total assets. C1, C2, D and E say NOT FOUND, E because only B ranked p84, so fusion dropped it.
- **`answer_fb_01319.md` (E right where C2 is not).** This is a substitute: no question has E right with both B and C2 wrong. AES restructuring costs: the gold answer is 0. B and E answer $0 from the parent-company statement (p215, ranked 3rd by B); C2 says NOT FOUND. It is a weak win, because the question says to answer 0 when the item is absent.

## 8. Decisions and problems

**Decisions**
- **Hand check:** all correct, so no fixes. `build_questions.py` regenerates an identical `questions.json`.
- **Reader and judge settings, as you confirmed:** `claude-sonnet-5-6`, no temperature (the model rejects it; the cache stands in), effort medium, top 5. The dry-run and pilot projection was about $18; the real cost was $16.59.
- **No server-side fallback model.** It was left out so that every answer comes from the one reader. Refusals would have been recorded; there were none.
- **Images** are sent at native 200 dpi and downscaled only by the API. Context labels are neutral (document and page).
- **Shared calls.** Identical requests share one call and one answer: A = B on 5 questions, C1 = C2 on 2. The judge likewise shares calls for identical (question, answer) pairs.
- **Judge labels are reported unchanged,** including the inconsistent fb_01911 (decision 1) and ORACLE's fb_00540 convention case.
- **Example rule 3 had no match**, since no question has E right with both B and C2 wrong. I added a documented fallback in `eval/score_answers.py`: the first question with E right and C2 not. Cases where E beats B are mostly charts, which example 1 already shows.
- **`results/answer_summary.md` now includes everything needed to check the judge:** counts, the gold-in-context split, the correct-without-gold lists, the 15-sample table, every disagreement and the example links. It is written by `eval/score_answers.py`.
- **E's tie-break** (best single rank, then B's rank) was fixed before scoring. Every method stores its top-20 ranking, so E needs no models.

**Problems**
- **API credit ran out in the first session,** after 252 calls and $8.85. The scripts now stop cleanly on credit, auth or budget errors, and the finishing run re-paid nothing.
- **Pilot double payment:** about $0.009 (section 6).
- **Judge inconsistency on fb_01911** (decision 1, section 5).
- **Numeric-check quirks,** which the judge disagreement list exposes. It reads "10" from "10-K", "19" from "COVID-19", aircraft model numbers (737, 787) and date notes as figures. It stays a cross-check, not a metric.
- **D tie ordering.** Some of D's top-5 orders changed because of exact bf16 ties; no hit changed.
- **Correction to the run-2b report** about p24 for fb_00585 (section 2).

**Files**
- New:
  - `methods/hybrid/hybrid.py`: method E.
  - `eval/llm.py`: client, cache, budget.
  - `eval/answers.py`: the reader.
  - `eval/judge.py`.
  - `eval/score_answers.py`: metrics, numeric check, judge sample, disagreements, examples.
  - `eval/finish_step3.sh`.
- Changed:
  - `eval/score_retrieval.py`: E, and stored rankings.
  - `data/scripts/build_questions.py` and `data/questions.json`: fb_00585.
  - `README.md`.
  - `results/examples/README.md`.
- Results:
  - `results/retrieval*`
  - `results/answers/reader_*.jsonl` and `judged_*.jsonl`
  - `results/answer_metrics.json`
  - `results/answer_summary.md`
  - `results/examples/answer_*.md`
