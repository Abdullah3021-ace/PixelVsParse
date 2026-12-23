# Example cases (retrieval only, open corpus)

Each image: the gold (evidence) page, then each method's top-1 page; green border = hit, red = miss. When B's page came from a table/figure summary, the detected crop is outlined in blue. `chart_14_first_hit.png` instead shows each method's first gold page in its top 5 (with its rank), or its top-1 page if there is none.

- `chart_07.png`: AES capital-allocation pie; $749M appears only as a label inside the chart. Both PixelRAG variants return the slide at rank 1. D returns the 2023 allocation-plan slide (p21) first and the gold slide second. A and B return a 10-K parent cash-flow schedule (B via its table summary) and never reach the slide in their top 5.
- `fb_00585.png`: Boeing's effective tax rate. A hits the income statement (p55) at rank 1. B's top-1 is p24, via the summary of a "selected GAAP results" table that states the rate ((0.6)% for 2022, 14.8% for 2021); p24 is not listed as evidence, so it scores as a miss. C1 and C2 return a Johnson & Johnson tax-rate page and D an Amcor tax page: nothing on a 10-K page image says which company it is.
- `fb_01028.png`: American Express geographies. B (via the summary of the geographic-operations table), C1 and C2 hit p155 at rank 1. A ranks a subsidiary list full of country names first, and D a business-overview page; neither has the gold page in its top 5.
- `chart_14_first_hit.png` (B's summary made the difference): J&J's largest pharmaceutical therapeutic area in Q4 2022. The slide's text layer holds the numbers, but A's chunks of that slide don't rank in its top 5 (its top-1 is the 10-K's full-year therapeutic-area table). B reaches the slide at rank 2 through the summary of the donut chart ("sales by therapeutic area, Q4 2022 … Immunology $4,118"). D hits at rank 1, C2 at rank 4; C1 misses.

# Answer-level examples (run 3, company filter)

Each file shows the question, the gold answer and pages, and for every method its top-5 context (✓ = a gold page), its answer and the judge's label. They are picked by fixed rules in `eval/score_answers.py`.

- `answer_chart_03.md`: chart, pixels right and text not found. AES's energy-storage share of the backlog, 22%, is a label inside a slide chart. C1, C2, D and E retrieve the slide and answer 22%. A and B never get it in their top 5 and answer NOT FOUND.
- `answer_fb_10420.md`: table, text right and pixels not found. AES's ROA is −0.02. A and B compute it from 10-K p84, which has both net loss and total assets (a gold page since run 4; in run 3 it was not, so this question counted as "correct without a gold page in context"). C1, C2, D and E don't retrieve it and answer NOT FOUND; E loses p84 because only B ranked it.
- `answer_fb_01319.md`: hybrid E right where its pixel input C2 is not. No question has E right with both B and C2 wrong. AES restructuring costs: the gold answer is 0. B and E answer $0 because p215, which B ranks 3rd, shows no restructuring line; C2 doesn't have p215 in its top 5 and says NOT FOUND. The question asks to state 0 when the item is absent, so this is a weak win: the answer is right because nothing was found.
