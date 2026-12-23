# Run 4: final fixes, statistics, figures and repo prep

No new reader or judge calls were made. Every answer was rebuilt from the cache: 420 of 420 reader requests and 420 of 420 judge requests hit it, and API spend stays at run 3's $16.59. The results to read are in [RESULTS.md](RESULTS.md); this report logs what changed and why.

## 1. What changed

- **Label overrides.**
  - New file [results/label_overrides.json](results/label_overrides.json) (method, id, label, reason), applied by `eval/score_answers.py`.
  - All five "about −3.25x, Adjusted EBIT negative, not covered" answers to fb_01911 count as correct: Text RAG, Detect + summarize, PixelRAG + LoRA, Hybrid and Oracle.
  - PixelRAG's and ColQwen2.5's "0.03x" answers stay wrong.
  - Net effect: Text RAG goes from 39 to 40 correct and Hybrid from 45 to 46. The other three already had the label CORRECT.
- **Evidence pages.** I checked all 51 pages cited by the 47 answers that were judged correct without a gold page in context (section 3).
  - 13 of the 51 pages were added through `data/scripts/build_questions.py` (`FB_EXTRA_PAGES`, with a comment stating the rule), across 10 questions.
  - `data/questions.json` was regenerated; diffed against a backup, only `evidence_pages` changed, and only for those 10 questions.
- **Retrieval rescored without re-retrieving.**
  - New option `eval.score_retrieval --regold` rewrites the stored `gold` field of every row, in both settings and for all six methods. Hits, rankings and timings were verified byte-identical to the backup.
  - The summary gained one column for the open corpus: how often the top page comes from another company.
- **Answers rescored from the cache.** `score_answers` now recomputes `context_has_gold` against the new gold pages and applies the overrides. `reader_*.jsonl` and `judged_*.jsonl` changed only in `context_has_gold`.
- **Paired statistics:** new script `eval/paired_stats.py`, which writes `results/paired_stats.json` and `.md`.
- **Figures:** new script `eval/make_figures.py`, which writes `results/figures/` (6 figures as PNG at 2x plus SVG) and `results/figures/numbers.md`, the check of every plotted number. matplotlib 3.11.2 was installed into `.venv`, a new dependency now noted in the README.
- **Write-up and repo files.** New: RESULTS.md, LICENSE, `upstream_issues/` (9 drafts plus an index) and this report. README.md gained a results section, run-4 commands and a licence section. The `results/examples/README.md` note on fb_10420 now says that p84 is gold.

## 2. Decisions

1. **The overrides keep the judge's own label.**
   - Each overridden row keeps the judge's label in `judge_label`, gets the final label in `label`, and carries `override_reason`.
   - Metrics use the final label.
   - The judge check (15 samples), the judge-vs-numeric disagreements (still 37) and the choice of the three answer examples all use the judge's own label, so they keep measuring the judge. The examples are unchanged: chart_03, fb_10420 and fb_01319.
   - The summary has a new "Label overrides" section.
2. **The evidence-page rule** is the one set by chart_02/08.
   - Add a page that states the gold answer's key values for the same item and period.
   - For a computed answer, a page that states one of its inputs exactly as a listed gold page does also qualifies.
   - Judgment or absence answers get no pages (for example "not a useful metric", or "0 if not outlined"): no single page states them, and adding pages that merely relate to them would make almost any page of that filing a hit.
3. **Oracle's context is frozen at run 3.**
   - The Oracle (gold pages) reader context is now read from `results/answers/oracle_context_run3.json`: the pages it was answered with in run 3.
   - Without this, the 10 changed questions would have produced new Oracle requests, which means new paid calls.
   - So Oracle was **not** re-asked with the 13 added pages. It already scores 59/60, and its one miss (fb_00540) is a gold-convention issue, not a missing page.
4. **fb_00540: Oracle's answer stays WRONG**, as instructed.
   - FinanceBench's gold for this question uses year-end inventory (10,069 / 1,055 = 9.5x), while the sibling question fb_00711 uses average inventory (2.7x). Oracle followed the average-inventory convention.
5. **Retrieval was regolded, not rerun.** Only the gold field changed, so no index was loaded and no GPU job ran.
6. **No open-corpus answers**, as instructed.
7. **Statistics choices.**
   - "Correct" means the final label CORRECT; PARTIAL counts as not correct.
   - The bootstrap uses one shared matrix of resample indices (numpy `default_rng(0)`, 10,000 × 60) for every pair, with a percentile interval.
   - McNemar is exact: a two-sided binomial test on the discordant questions.
   - I added a Holm-adjusted column over the 10 non-oracle comparisons, plus Oracle vs Text RAG and Oracle vs Detect + summarize as reference rows. "Each vs Detect + summarize" leaves out Text RAG vs Detect + summarize, because it is the first row with the sign flipped.
8. **Figure choices** (made with the dataviz skill).
   - **Colors:** orange for the text methods (Text RAG `#f47230`, Detect + summarize `#a8471a`); blue for the image methods (PixelRAG `#84b9f3`, ColQwen2.5 `#257de0`, PixelRAG + LoRA `#1757ac`); gray `#7a7a7a` for the hybrid; Oracle as a dashed `#666666` line.
   - **Validation:** I ran the skill's validator in the sorted bar order. The worst adjacent pair is ΔE 16.2 for colour-vision deficiency and 17.1 for normal vision.
   - **Known validator flags, accepted:**
     - The gray "fails" the chroma floor. That is the neutral the brief asked for.
     - Two in-family pairs sit below the all-pairs floor. This is by design: one colour family per method type. Every bar is named on the axis, so colour never carries identity alone. The fixed order in the type and setting figures keeps those two pairs apart.
     - Two light fills fall below 3:1 contrast. Every bar carries a printed value.
   - **Canvas:** 1200 × 1500 CSS px (the SVG size); the PNG is 2400 × 3000.
   - **Reproducibility:** SVG text is kept as text, with no timestamp and a fixed id salt, so reruns are byte-identical (checked).
   - **Example figures:**
     - chart_03 uses the company-filter setting, which is where answers exist. The two pages shown are each method's top-1. Text RAG's other four pages did not include the slide either.
     - fb_00585 uses the open corpus, as asked. "PixelRAG" there is base PixelRAG; PixelRAG + LoRA has the same top page (J&J 10-K p68), which the footnote says. Both pages are asserted from the stored retrieval rows.
9. **Cost subtitle:** "five page images cost 3.6x as much to read as five text chunks" is PixelRAG + LoRA's reader cost per question divided by Text RAG's (3.578). It is computed in the figure script and checked against the raw rows.
10. **REPORT_STEP3.md is left as written.** It records run 3 as it stood. RESULTS.md supersedes its tables, which predate the override (39 and 45 there, now 40 and 46) and the new gold pages.

## 3. Override and evidence-page tables

### fb_01911 override (results/label_overrides.json)

| method | answer (short) | judge label | final label |
|---|---|---|---|
| Text RAG | about −3.25x, Adjusted EBIT negative, not covered | WRONG | CORRECT |
| Detect + summarize | same | CORRECT | CORRECT |
| PixelRAG + LoRA | same | CORRECT | CORRECT |
| Hybrid | same | WRONG | CORRECT |
| Oracle (gold pages) | same | CORRECT | CORRECT |
| PixelRAG, ColQwen2.5 | 0.03x | WRONG | WRONG (no override) |

The JSON file holds the reason string for each entry. Before writing the file I asserted that the five answers contain "3.25" and the other two contain "0.03".

### Evidence pages: every page cited by a correct answer whose context had no gold page

These are 47 correct answers across the six methods, citing 51 distinct pages. Oracle always has gold pages, so it has no such cases. Every cited page was inside the method's context. 13 pages were added and 38 were not.

| # | question | page | cited by (correct, gold not in context) | decision | why |
|---:|---|---|---|---|---|
| 1 | fb_00215 | VERIZON 10-K p21 | Detect + summarize | **ADD** | MD&A states operating revenues $136,835M, the same input gold p23 states (gold p56 gives the other input) |
| 2 | fb_00215 | VERIZON 10-K p54 | Detect + summarize | **ADD** | income statement: operating revenues $136,835M, same input as gold p23 |
| 3 | fb_00382 | MGMRESORTS Q4 release p3 | ColQwen2.5 | **ADD** | Las Vegas Strip Adjusted Property EBITDAR $3.1B of $3.5B consolidated (~90%) |
| 4 | fb_00382 | MGMRESORTS Q4 release p4 | ColQwen2.5 | **no** | only Regional Operations and MGM China figures; no Las Vegas share |
| 5 | fb_00382 | MGMRESORTS Q4 release p15 | ColQwen2.5 | **no** | Las Vegas Strip reconciliation only; no consolidated total to compare against |
| 6 | fb_00464 | BOEING 10-K p22 | PixelRAG, PixelRAG + LoRA, Hybrid | **no** | does not mention cyclicality; the reader inferred it (C1/C2 said the page doesn't use the word) |
| 7 | fb_00464 | BOEING 10-K p62 | PixelRAG, Hybrid | **no** | does not mention cyclicality; inferred by the reader |
| 8 | fb_00563 | AMD 10-K p43 | PixelRAG | **ADD** | segment sales changes: Data Center +64%, Gaming +21%, Client −10%, Embedded up |
| 9 | fb_00684 | AMCOR 10-K p29 | ColQwen2.5 | **ADD** | gross profit 2,725 (18.5%) vs 2,820 (19.4%): the gold's values |
| 10 | fb_00720 | AMERICANEXPRESS 10-K p29 | ColQwen2.5 | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 11 | fb_00720 | AMERICANEXPRESS 10-K p44 | Detect + summarize | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 12 | fb_00720 | AMERICANEXPRESS 10-K p45 | PixelRAG, PixelRAG + LoRA | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 13 | fb_00720 | AMERICANEXPRESS 10-K p47 | Text RAG, PixelRAG, PixelRAG + LoRA, Hybrid | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 14 | fb_00720 | AMERICANEXPRESS 10-K p49 | Hybrid | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 15 | fb_00720 | AMERICANEXPRESS 10-K p85 | ColQwen2.5 | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 16 | fb_00723 | AMERICANEXPRESS 10-K p45 | Text RAG, PixelRAG, PixelRAG + LoRA, Hybrid | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 17 | fb_00723 | AMERICANEXPRESS 10-K p46 | ColQwen2.5 | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 18 | fb_00723 | AMERICANEXPRESS 10-K p47 | PixelRAG + LoRA | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 19 | fb_00723 | AMERICANEXPRESS 10-K p57 | Detect + summarize | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 20 | fb_00723 | AMERICANEXPRESS 10-K p72 | Text RAG | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 21 | fb_00723 | AMERICANEXPRESS 10-K p92 | ColQwen2.5 | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 22 | fb_00723 | AMERICANEXPRESS 10-K p99 | Hybrid | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 23 | fb_00723 | AMERICANEXPRESS 10-K p150 | ColQwen2.5 | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 24 | fb_00723 | AMERICANEXPRESS 10-K p154 | Detect + summarize | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 25 | fb_00723 | AMERICANEXPRESS 10-K p155 | Hybrid | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 26 | fb_00723 | AMERICANEXPRESS 10-K p236 | ColQwen2.5 | **no** | gold is a judgment (gross/operating margin is not a useful metric for AmEx), drawn from the absence of a cost-of-sales line in the full income statement (p96); this page states no value for it, and adding such pages would make almost any AmEx page a hit |
| 27 | fb_00757 | AMD 10-K p69 | Detect + summarize, PixelRAG + LoRA, Hybrid | **ADD** | Customer A accounted for 16% of FY2022 net revenue |
| 28 | fb_00757 | AMD 10-K p80 | PixelRAG + LoRA | **no** | 18% of accounts receivable: a different item |
| 29 | fb_00956 | JOHNSON_JOHNSON Q4 deck p21 | Detect + summarize, PixelRAG, PixelRAG + LoRA, ColQwen2.5, Hybrid | **ADD** | deck: FY sales $94.9B, +1.3% reported (the gold's value) |
| 30 | fb_00956 | JOHNSON_JOHNSON Q4 deck p38 | Hybrid | **ADD** | deck table: sales $94,943 vs $93,775, +1.3% |
| 31 | fb_00956 | JOHNSON_JOHNSON 10-K p47 | Text RAG | **no** | 10-K sales 94,943 vs 93,775 imply 1.2%, not the stated 1.3% |
| 32 | fb_00995 | AMD 10-K p7 | PixelRAG, PixelRAG + LoRA | **no** | one segment's products only |
| 33 | fb_00995 | AMD 10-K p8 | PixelRAG | **no** | one segment's products only |
| 34 | fb_00995 | AMD 10-K p9 | PixelRAG + LoRA | **no** | one segment's products only |
| 35 | fb_00995 | AMD 10-K p11 | PixelRAG | **no** | brands and customers, not the product list |
| 36 | fb_00995 | AMD 10-K p26 | PixelRAG, PixelRAG + LoRA | **no** | risk factor about semi-custom products |
| 37 | fb_00995 | AMD 10-K p60 | ColQwen2.5, Hybrid | **ADD** | Note 1 lists the full product range |
| 38 | fb_01148 | AMCOR 10-K p30 | PixelRAG + LoRA, Hybrid | **ADD** | "global leader in developing and producing responsible packaging" |
| 39 | fb_01148 | AMCOR 10-K p55 | Text RAG, Detect + summarize, PixelRAG + LoRA, ColQwen2.5, Hybrid | **ADD** | same statement as p30 |
| 40 | fb_01290 | BOEING 10-K p24 | Detect + summarize | **no** | no company-wide U.S. government share and no "limited number of commercial airlines" |
| 41 | fb_01290 | BOEING 10-K p41 | PixelRAG + LoRA | **no** | no company-wide U.S. government share and no "limited number of commercial airlines" |
| 42 | fb_01290 | BOEING 10-K p62 | Text RAG | **no** | no company-wide U.S. government share and no "limited number of commercial airlines" |
| 43 | fb_01290 | BOEING 10-K p63 | Text RAG | **no** | no company-wide U.S. government share and no "limited number of commercial airlines" |
| 44 | fb_01290 | BOEING 10-K p115 | Detect + summarize, PixelRAG + LoRA | **no** | BDS segment only (89% U.S. government), not the company-wide 40% |
| 45 | fb_01290 | BOEING 10-K p116 | Detect + summarize | **no** | BGS segment only (33% U.S. government), not the company-wide 40% |
| 46 | fb_01319 | AES 10-K p202 | Detect + summarize | **no** | unaudited quarterly data; the gold answer (0) comes from the absence of a line in the income statement |
| 47 | fb_01319 | AES 10-K p215 | Detect + summarize, Hybrid | **no** | parent-only Schedule I; the answer comes from absence, not a stated value |
| 48 | fb_01351 | AMERICANEXPRESS 10-K p49 | PixelRAG, PixelRAG + LoRA | **ADD** | "effective tax rate was 21.6 percent and 24.6 percent for 2022 and 2021" |
| 49 | fb_01964 | AMERICANEXPRESS 10-K p65 | ColQwen2.5 | **no** | no liability breakdown; ColQwen2.5's reader inferred that deposits ($110.2B) are the largest |
| 50 | fb_01964 | AMERICANEXPRESS 10-K p68 | ColQwen2.5 | **no** | no liability breakdown; inferred by the reader |
| 51 | fb_10420 | AES 10-K p84 | Text RAG, Detect + summarize | **ADD** | net loss attributable to AES $(546)M; total assets $38,363M (2022) and $32,963M (2021) |

The table is generated from the cited-page list and asserted against `data/questions.json`: every ADD page is in `evidence_pages`, and no "no" page is.

**Effect on the "correct without gold in context" cases.** 23 of the 47 now have a gold page in context. The 24 left are all judgment or absence answers, or answers inferred from partial pages:

| Method | before | after |
|---|---:|---:|
| Text RAG | 6 | 4 |
| Detect + summarize | 9 | 4 |
| PixelRAG | 7 | 4 |
| PixelRAG + LoRA | 9 | 5 |
| ColQwen2.5 | 8 | 3 |
| Hybrid | 8 | 4 |

### Retrieval before and after the new gold pages (counts of 60)

| Method | open hit@1 | open hit@5 | company hit@1 | company hit@5 |
|---|---|---|---|---|
| Text RAG | 18 → 22 | 32 → 34 | 20 → 24 | 35 → 37 |
| Detect + summarize | 12 → 18 | 35 → 40 | 13 → 19 | 36 → 41 |
| PixelRAG | 14 → 15 | 30 → 31 | 18 → 19 | 35 → 38 |
| PixelRAG + LoRA | 15 → 16 | 31 → 33 | 19 → 20 | 39 → 43 |
| ColQwen2.5 | 20 → 23 | 32 → 37 | 25 → 29 | 36 → 41 |
| Hybrid | 18 → 20 | 34 → 37 | 19 → 21 | 39 → 43 |

The text methods gain most on hit@1. Most added pages are text-heavy pages (MD&A, notes, statements) that restate a value. That is expected: the review only looked at pages that some method had already retrieved.

### Answers after the run-4 changes (company filter, counts of 60)

| Method | correct | partial | wrong | not found | gold in context |
|---|---:|---:|---:|---:|---:|
| Text RAG | 40 | 1 | 0 | 19 | 37 |
| Detect + summarize | 40 | 2 | 1 | 17 | 41 |
| PixelRAG | 41 | 2 | 1 | 16 | 38 |
| PixelRAG + LoRA | 48 | 1 | 0 | 11 | 43 |
| ColQwen2.5 | 43 | 1 | 1 | 15 | 41 |
| Hybrid | 46 | 2 | 0 | 12 | 43 |
| Oracle (gold pages) | 59 | 0 | 1 | 0 | 60 |

## 4. Paired statistics

60 questions, every method answered all of them. Difference = first minus second, in percentage points. 95% CI = paired bootstrap (10,000 resamples of the 60 questions, seed 0). McNemar p = exact two-sided test on the questions where exactly one of the two is correct ("only first" / "only second"). p values are unadjusted; the last column is Holm-adjusted over the 10 non-oracle comparisons.

| Comparison | correct (of 60) | difference | 95% CI | only first / only second | McNemar p | Holm p |
|---|---|---:|---|---:|---:|---:|
| Detect + summarize vs Text RAG | 40 vs 40 | 0.0 | -10.0 to +10.0 | 5 / 5 | 1.00 | 1.00 |
| PixelRAG vs Text RAG | 41 vs 40 | +1.7 | -11.7 to +15.0 | 9 / 8 | 1.00 | 1.00 |
| PixelRAG + LoRA vs Text RAG | 48 vs 40 | +13.3 | 0.0 to +26.7 | 13 / 5 | 0.096 | 0.87 |
| ColQwen2.5 vs Text RAG | 43 vs 40 | +5.0 | -10.0 to +20.0 | 12 / 9 | 0.66 | 1.00 |
| Hybrid vs Text RAG | 46 vs 40 | +10.0 | -3.3 to +23.3 | 11 / 5 | 0.21 | 1.00 |
| PixelRAG vs Detect + summarize | 41 vs 40 | +1.7 | -13.3 to +16.7 | 12 / 11 | 1.00 | 1.00 |
| PixelRAG + LoRA vs Detect + summarize | 48 vs 40 | +13.3 | 0.0 to +28.3 | 14 / 6 | 0.12 | 0.92 |
| ColQwen2.5 vs Detect + summarize | 43 vs 40 | +5.0 | -10.0 to +20.0 | 13 / 10 | 0.68 | 1.00 |
| Hybrid vs Detect + summarize | 46 vs 40 | +10.0 | -3.3 to +23.3 | 11 / 5 | 0.21 | 1.00 |
| PixelRAG + LoRA vs PixelRAG | 48 vs 41 | +11.7 | +5.0 to +20.0 | 7 / 0 | 0.016 | 0.16 |
| Oracle (gold pages) vs Text RAG | 59 vs 40 | +31.7 | +20.0 to +43.3 | 19 / 0 | <0.001 | reference |
| Oracle (gold pages) vs Detect + summarize | 59 vs 40 | +31.7 | +20.0 to +43.3 | 19 / 0 | <0.001 | reference |

**Reading.**
- Only PixelRAG + LoRA vs PixelRAG has p < 0.05: all 7 discordant questions favour the LoRA. It does not survive Holm (0.16).
- PixelRAG + LoRA vs either text method: +13.3 points. The 95% CI starts at 0 (Text RAG) or −0.04 (Detect + summarize), and p is 0.096 and 0.12. That is a lead, not a significant win at 60 questions.
- Detect + summarize vs Text RAG is an exact tie: 5 questions each way.

## 5. Figures (results/figures/)

| File | Shows |
|---|---|
| `accuracy.png` / `.svg` | % correct per method, sorted, count on each bar, Oracle as a dashed line (98%, 59/60) |
| `by_type.png` / `.svg` | % correct on text (19), table (25) and chart (16) questions for the 6 retrieval methods; Oracle line in each panel |
| `cost_vs_accuracy.png` / `.svg` | reader cost per question (x) against % correct (y), one labelled dot per method; Oracle line at 98% ($0.017) |
| `example_chart.png` / `.svg` | chart_03: Text RAG's top page (AES 10-K p22, answer NOT FOUND) against PixelRAG + LoRA's top page (AES slide p5, answer 22%, the slice outlined) |
| `example_wrong_company.png` / `.svg` | fb_00585, open corpus: Text RAG's top page (Boeing 10-K p55, a gold page) against PixelRAG's (J&J 10-K p68, a tax-rate table) |
| `retrieval_settings.png` / `.svg` | hit@5 per method, open corpus (light) against company filter (dark), paired bars |
| `numbers.md` | the check of all 92 plotted numbers |

**Number check.** Every number on a figure is registered with the JSON value it came from: answer_metrics.json, retrieval_metrics.json, the reader cost, or the question data. The check then recomputes each one independently from the raw rows:
- correct counts from `judged_*.jsonl` plus the overrides;
- hit@5 from the stored hits against the current gold pages;
- cost from `reader_*.jsonl`.

All 92 match, and the script asserts it. The tables in RESULTS.md were also checked programmatically against the JSON files: 39 table rows, 0 mismatches.

I looked at every figure after rendering and fixed what I saw:
- clipped method names;
- count labels colliding with the oracle line (the counts now sit on a white backing);
- an oracle label split over two lines;
- legend spacing (it is now measured);
- a dot label away from its dot.

## 6. Repo prep

- **README.md:**
  - a Results section with the headline, a link to RESULTS.md, the six figures and the run-4 commands;
  - a status line pointing to `upstream_issues/` and this report;
  - a Licence section.
- **LICENSE:**
  - MIT, copyright "2026 Aatmaj Salunke", the name from the repo's git config.
  - A scope note under it says the licence covers our code only. `data/` keeps FinanceBench's CC BY-NC 4.0, and the page renders of company filings and slides are not covered.

### Git history scan (all 5 commits, `git grep` on every commit's tree, plus commit messages)

Every line ever committed is in some commit's tree, so this covers the full history. Only commit and file names were printed, never matching contents.

| Pattern | Hits | Details |
|---|---|---|
| Anthropic key prefix | **none** | not in any commit; also not in the working tree outside the git-ignored `.env` |
| `ANTHROPIC_API_KEY=` | 3 commits (88b7af0, 0a7d1ef, 904443b), 1 file | `methods/detect_summarize/summarize.py` line 7, a docstring placeholder: "(gitignored; one line ANTHROPIC_API_KEY=...)". No value. |
| Absolute home-directory paths | 5 commits (all), 1 file | `REPORT_SETUP.md` line 210: the local project path in decision 1 ("Project location"). It revealed the local username, not a secret. Fixed before publishing: the line now uses a relative path, and the public branch has a fresh one-commit history, so the old line is never published. |
| `.env` | never committed | `.gitignore` line 2 covers it |
| commit messages | clean | no key text, paths, or attribution lines |

All files added in run 4 are free of absolute home-directory paths (checked).

### Third-party content in the repo (tracked, or added in this commit)

Nothing was deleted.

| content | files | size | what |
|---|---:|---:|---|
| Slide renders (PNG) | 14 | 3.01 MB | AES, J&J and Verizon Q4 2022 earnings slides; used to hand-check the 16 chart questions |
| Example page composites (PNG) | 4 | 1.67 MB | page renders from 10-Ks and slides, from runs 2/2b |
| Figure page renders (PNG + SVG) | 4 | 2.08 MB | AES 10-K p22 + AES slide p5; Boeing 10-K p55 + J&J 10-K p68 (embedded in each file) |
| FinanceBench data (CC BY-NC 4.0) | 2 | 0.17 MB | 44 FinanceBench questions, answers, justifications and evidence text (filing excerpts) |
| Filing excerpts | 1 | 0.01 MB | short text snippets around matched numbers, from the duplicate check of the chart answers |
| Questions/answers in results | 18 | 1.23 MB | FinanceBench questions and gold answers, plus model answers quoting filing values |
| **Not tracked** (gitignored): `data/pdfs/` (13 source PDFs), `indexes/` (722 MB page JPEGs, 167 MB crops, Claude summaries of crops, 4.0 GB merged model, LLM cache) | – | – | stays local |

Per file:

| file | bytes |
|---|---:|
| `data/chart_pages/AES_2022Q4_PRESENTATION_p11.png` | 67,050 |
| `data/chart_pages/AES_2022Q4_PRESENTATION_p19.png` | 144,109 |
| `data/chart_pages/AES_2022Q4_PRESENTATION_p27.png` | 106,507 |
| `data/chart_pages/AES_2022Q4_PRESENTATION_p28.png` | 118,563 |
| `data/chart_pages/AES_2022Q4_PRESENTATION_p29.png` | 162,381 |
| `data/chart_pages/AES_2022Q4_PRESENTATION_p5.png` | 152,821 |
| `data/chart_pages/AES_2022Q4_PRESENTATION_p6.png` | 81,533 |
| `data/chart_pages/JOHNSON_JOHNSON_2022Q4_PRESENTATION_p19.png` | 145,556 |
| `data/chart_pages/JOHNSON_JOHNSON_2022Q4_PRESENTATION_p21.png` | 140,393 |
| `data/chart_pages/JOHNSON_JOHNSON_2022Q4_PRESENTATION_p22.png` | 427,021 |
| `data/chart_pages/JOHNSON_JOHNSON_2022Q4_PRESENTATION_p23.png` | 571,380 |
| `data/chart_pages/JOHNSON_JOHNSON_2022Q4_PRESENTATION_p24.png` | 649,164 |
| `data/chart_pages/JOHNSON_JOHNSON_2022Q4_PRESENTATION_p26.png` | 181,427 |
| `data/chart_pages/VERIZON_2022Q4_PRESENTATION_p3.png` | 209,781 |
| `results/examples/chart_07.png` | 246,848 |
| `results/examples/chart_14_first_hit.png` | 419,506 |
| `results/examples/fb_00585.png` | 567,862 |
| `results/examples/fb_01028.png` | 519,563 |
| `results/figures/example_chart.png` | 659,546 |
| `results/figures/example_chart.svg` | 404,273 |
| `results/figures/example_wrong_company.png` | 665,303 |
| `results/figures/example_wrong_company.svg` | 453,270 |

## 7. Upstream issue drafts (upstream_issues/, nothing filed)

| File | For | Merges UPSTREAM_ISSUES.md # |
|---|---|---|
| `pixelrag_01_single_file_source.md` | PixelRAG | 1 |
| `pixelrag_02_quickstart_serve.md` | PixelRAG | 2 + 3 |
| `pixelrag_03_macos_openmp.md` | PixelRAG | 4 |
| `pixelrag_04_peft_adapter_noop.md` | PixelRAG | 5 |
| `pixelrag_05_adapter_in_index_build.md` | PixelRAG | 6 |
| `pixelrag_06_small_fixes.md` | PixelRAG | 7 + 8 + 9 |
| `pixelrag_07_suggestions.md` | PixelRAG | the "not bugs" notes |
| `financebench_readme_note.md` | FinanceBench | 10 |
| `colpali_mps_segfault.md` | colpali-engine / transformers | 11, flagged "reproduce on a second machine before filing" |

Each file has a title line, a short description, a minimal repro, the environment and a suggested fix. `upstream_issues/README.md` indexes them.

## 8. Files

- **New:**
  - code and data: `eval/paired_stats.py`, `eval/make_figures.py`, `results/label_overrides.json`, `results/answers/oracle_context_run3.json`;
  - results: `results/paired_stats.json`, `results/paired_stats.md`, `results/figures/` (13 files);
  - documents: `RESULTS.md`, `LICENSE`, `upstream_issues/` (10 files), `REPORT_STEP4.md`.
- **Changed:**
  - code: `data/scripts/build_questions.py`, `eval/answers.py` (frozen Oracle context), `eval/score_answers.py` (overrides, gold-context refresh, summary sections), `eval/score_retrieval.py` (`--regold`, the other-company column);
  - data: `data/questions.json`;
  - results: `results/answers/*.jsonl` (`context_has_gold` only), `results/retrieval/**.jsonl` (`gold` only), `results/answer_metrics.json`, `results/answer_summary.md`, `results/retrieval_metrics.json`, `results/retrieval_summary.md`, `results/examples/answer_fb_10420.md`, `results/examples/README.md`;
  - `README.md`.

Reproduce run 4 (free, cache only):

```bash
.venv/bin/python data/scripts/build_questions.py
.venv/bin/python -m eval.answers --collect && .venv/bin/python -m eval.judge --collect
.venv/bin/python -m eval.score_retrieval --regold --summarize
.venv/bin/python -m eval.score_answers
.venv/bin/python -m eval.paired_stats
.venv/bin/python -W ignore -m eval.make_figures
```
