"""Build data/questions.json from the FinanceBench subset + hand-written chart questions.

Usage:
    .venv/bin/python data/scripts/build_questions.py

Inputs:  data/financebench_subset.json (from financebench_subset.py)
Output:  data/questions.json

Type tags for FinanceBench questions were assigned by rendering each evidence
page (see REPORT_SETUP.md) and checking where the answer-bearing evidence sits.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# financebench_id -> (type, needs_human_check, tag_reason)
FB_TAGS = {
    # AES 10-K
    "financebench_id_01319": ("table", False, "Answer (0) comes from absence of a restructuring line in the income statement table."),
    "financebench_id_00540": ("table", False, "Inventory and cost of sales read from balance sheet + income statement tables."),
    "financebench_id_10420": ("table", False, "Net income and total assets read from income statement + balance sheet tables."),
    # Amcor 10-K
    "financebench_id_00799": ("table", False, "Quick ratio inputs read from the consolidated balance sheet table."),
    "financebench_id_01079": ("text", False, "Acquisitions described in prose paragraphs of Note 5."),
    "financebench_id_01148": ("text", False, "Industry stated in the Item 1 Business prose."),
    "financebench_id_00684": ("table", False, "Gross profit / net sales read from the income statement table."),
    # AMD 10-K
    "financebench_id_00222": ("table", False, "Quick ratio inputs read from the consolidated balance sheet table."),
    "financebench_id_00995": ("text", False, "Products listed in bulleted prose in Item 1 Overview."),
    "financebench_id_01198": ("text", False, "Revenue drivers stated in MD&A overview prose."),
    "financebench_id_00917": ("text", False, "Operating income driver stated in MD&A overview prose."),
    "financebench_id_01279": ("table", False, "Operating/investing/financing totals read from the cash flow statement table."),
    "financebench_id_00563": ("table", False, "Segment revenue FY21 vs FY22 read from the segment results table."),
    "financebench_id_00757": ("text", False, "Customer concentration (16%) stated in a prose sentence."),
    # American Express 10-K
    "financebench_id_00476": ("table", True, "Answer 'none' comes from the small Section 12(b) securities table on the 10-K cover page; borderline table/text."),
    "financebench_id_01028": ("table", False, "Geographies are the column headers of the geographic operations table."),
    "financebench_id_00723": ("table", True, "Judgement answer ('not a useful metric') rests on the income statement table having no COGS/operating-income structure."),
    "financebench_id_00720": ("table", True, "Judgement answer ('not a useful metric') rests on the income statement table having no COGS/gross-profit line."),
    "financebench_id_01351": ("table", False, "Effective tax rates read from 'Table 1: Summary of Financial Performance'."),
    "financebench_id_01964": ("table", False, "Largest liability read from the consolidated balance sheet table."),
    "financebench_id_01981": ("text", False, "Card Member retention stated in Business Environment prose."),
    # Best Buy 10-K
    "financebench_id_00685": ("table", False, "Gross profit / revenue by year read from the statement of earnings table."),
    "financebench_id_01077": ("text", False, "Acquisitions described in prose under Note 2 Acquisitions."),
    "financebench_id_01275": ("table", False, "Cash flow totals read from the cash flow statement table."),
    # Boeing 10-K
    "financebench_id_00517": ("table", False, "Segment revenue shares computed from the business segment data table."),
    "financebench_id_01091": ("text", False, "Lion Air / Ethiopian Airlines litigation described in prose."),
    "financebench_id_00678": ("table", False, "Revenue and cost lines read from the consolidated statement of operations table."),
    "financebench_id_01290": ("text", False, "Customers described in risk-factor prose across three pages."),
    "financebench_id_00464": ("text", False, "Cyclicality stated in risk-factor prose."),
    "financebench_id_00494": ("text", False, "Production rate plans stated in risk-factor prose."),
    "financebench_id_00585": ("table", False, "Tax expense and pre-tax loss read from the statement of operations table."),
    # Johnson & Johnson 10-K
    "financebench_id_00956": ("text", True, "1.3% growth is stated in the opening sentence but also in the sales-change table on the same page."),
    "financebench_id_00669": ("text", True, "Drivers are in bullets under the charts; the page is mostly bar charts of cost ratios."),
    "financebench_id_00711": ("table", False, "Inventory and cost of products sold read from balance sheet + statement of earnings tables."),
    # MGM Resorts earnings release
    "financebench_id_00382": ("table", False, "Adjusted Property EBITDAR by region read from the supplemental data table."),
    "financebench_id_01911": ("table", False, "Adjusted EBIT inputs and interest expense read from the EBITDAR reconciliation table."),
    "financebench_id_01912": ("text", False, "Regional revenue changes stated in bullet-point prose."),
    # Ulta Beauty earnings release
    "financebench_id_00601": ("text", False, "SG&A drivers stated in bullet-point prose."),
    "financebench_id_00603": ("text", False, "Inventory increase driver stated in Balance Sheet prose."),
    "financebench_id_00605": ("text", False, "Q4 and full-year repurchase amounts stated in Share Repurchase prose."),
    "financebench_id_00606": ("text", False, "Wage deleverage stated in SG&A bullet prose (answer requires inference)."),
    # Verizon 10-K
    "financebench_id_00216": ("table", False, "Quick ratio inputs read from the consolidated balance sheet table."),
    "financebench_id_00215": ("table", False, "Total assets and revenue read from balance sheet + operating revenue tables."),
    "financebench_id_00566": ("table", False, "Total debt 2022 vs 2021 read from the Note 7 debt table."),
}

CHART_REASON = (
    "Value appears only as a data label inside a vector chart (no prose or table on the "
    "page states it); identifying it requires the chart's {how}."
)

# (doc, page, question, answer, evidence_text, how)
CHARTS = [
    ("VERIZON_2022Q4_PRESENTATION.pdf", 3,
     "According to Verizon's 4Q 2022 earnings presentation, how much of Verizon's 4Q 2022 total revenue came from 'Service & other' (in $ billions)?",
     "$27.6 billion",
     "Chart 'Total revenue ($B)': stacked bar 4Q 2022 = $35.3 total; red segment (legend: Service & other) labelled $27.6; grey segment = Wireless equipment.",
     "legend colour (red = Service & other) and bar position (4Q 2022)"),
    ("VERIZON_2022Q4_PRESENTATION.pdf", 3,
     "According to Verizon's 4Q 2022 earnings presentation, what was Verizon's Total Wireless service revenue for full-year 2021 (in $ billions)?",
     "$68.5 billion",
     "Chart 'Total Wireless service revenue ($B)', annual panel: 2021 bar labelled $68.5, 2022 bar labelled $74.4 (8.6% Y/Y).",
     "panel (annual vs quarterly) and bar position (2021)"),
    ("AES_2022Q4_PRESENTATION.pdf", 5,
     "In AES's fourth quarter and full year 2022 financial review, what percentage of AES's 12.2 GW backlog under long-term PPAs is energy storage?",
     "22%",
     "Right pie (technology mix of 12.2 GW backlog): Solar 45%, Wind 27%, Energy Storage 22%, Gas 5%, Hydro 1%.",
     "pie-slice labels"),
    ("AES_2022Q4_PRESENTATION.pdf", 5,
     "In AES's fourth quarter and full year 2022 financial review, what share of the 12.2 GW backlog was signed but not yet under construction?",
     "55%",
     "Left pie (status of 12.2 GW backlog): Signed, Not Yet Under Construction 55%; Signed, Under Construction 45%.",
     "pie-slice to category-label association"),
    ("AES_2022Q4_PRESENTATION.pdf", 6,
     "How many GW of AES's development pipeline (as of December 31, 2022) are located in CAISO?",
     "11.2 GW",
     "Waterfall 'Capacity in GW': PJM 12.8, CAISO 11.2, Rest of US 27.0, Total US Pipeline 51.0, Rest of World 12.8, Total Pipeline 63.8.",
     "bar-to-axis-label association (CAISO)"),
    ("AES_2022Q4_PRESENTATION.pdf", 11,
     "According to AES's PPA signings chart in its Q4 2022 financial review, how many GW of PPAs did AES sign in 2019?",
     "2.8 GW",
     "Waterfall 'Capacity in GW' of PPA signings: 2016 0.1, 2017 0.8, 2018 1.9, 2019 2.8, 2020 3.0, 2021 5.0, 2022 5.2, 2023-2025 14.0-17.0, Total 32.8-35.8.",
     "bar-to-year association"),
    ("AES_2022Q4_PRESENTATION.pdf", 19,
     "In AES's 2022 parent capital allocation, how much discretionary cash was used for investments in subsidiaries (in $ millions)?",
     "$749 million",
     "Pie 'Discretionary Cash - Uses ($1,307)': Investments in Subsidiaries $749, Shareholder Dividend $494, Revolver Repayment $40, Ending Cash $24.",
     "pie-slice to label association"),
    ("AES_2022Q4_PRESENTATION.pdf", 27,
     "As of December 31, 2022, how much of AES's recourse debt matures in 2025 (in $ millions)?",
     "$900 million",
     "Bar chart of recourse debt maturities ($MM): 2024 $200, 2025 $900, 2026-2031 $2,500.",
     "bar-to-year association"),
    ("AES_2022Q4_PRESENTATION.pdf", 28,
     "As of December 31, 2022, how much of AES's non-recourse debt was at its Utilities businesses (in $ millions)?",
     "$4,975 million (26% of non-recourse debt)",
     "Pie of $18.8B non-recourse debt ($MM): Utilities $4,975 (26%), Generation $13,843 (74%).",
     "pie-slice to category-label association"),
    ("AES_2022Q4_PRESENTATION.pdf", 29,
     # run 2b: scoped to the deck, because the 10-K states a different total recourse debt
     # ($3,894M carrying value on pp. 166-167 and 218) than this slide's $3,600M
     "According to AES's Q4 2022 financial review presentation, how much recourse debt did AES have as of December 31, 2022, and what share of total debt was it?",
     "$3,600 million, 16% of total debt",
     "Pie of total debt ($MM): Recourse Debt $3,600 (16%), Non-Recourse Debt $18,818 (84%).",
     "pie-slice to category-label association"),
    ("JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", 19,
     "According to Johnson & Johnson's Q4 2022 earnings presentation, what were J&J's adjusted earnings in Q4 2021 (in $ billions)?",
     "$5.7 billion",
     "Panel 'Adjusted Earnings': Q4 2022 bar $6.2, Q4 2021 bar $5.7 (9.5%).",
     "bar-to-period association within the Adjusted Earnings panel"),
    ("JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", 21,
     "According to Johnson & Johnson's Q4 2022 earnings presentation, what were J&J's full-year 2022 adjusted earnings (in $ billions)?",
     "$27.0 billion",
     "Panel 'Adjusted Earnings' (Full Year 2022 Financial Highlights): 2022 bar $27.0, 2021 bar $26.2 (3.2%).",
     "bar-to-year association within the Adjusted Earnings panel"),
    ("JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", 22,
     "What were Johnson & Johnson's worldwide Oral Care sales in Q4 2022 (in $ millions)?",
     "$370 million",
     "Consumer Health donut 'WW Sales $MM' (total $3,767): OTC $1,569; Skin Health/Beauty $1,088; Oral Care $370; Baby Care $356; Women's Health $220; Wound Care/Other $163.",
     "donut-segment labels"),
    ("JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", 23,
     "Which Johnson & Johnson Pharmaceutical therapeutic area had the largest worldwide sales in Q4 2022, and what were those sales (in $ millions)?",
     "Immunology, $4,118 million",
     "Pharmaceutical donut 'WW Sales $MM' (total $13,163): Immunology $4,118; Oncology $3,927; Neuroscience $1,737; Infectious Diseases $1,540; CVM/Other $971; PH $870.",
     "donut-segment labels (comparison across segments)"),
    ("JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", 24,
     "What were Johnson & Johnson MedTech's worldwide Vision sales in Q4 2022 (in $ millions)?",
     "$1,145 million",
     "MedTech donut 'WW Sales $MM' (total $6,776): Surgery $2,384; Orthopaedics $2,148; Vision $1,145; Interventional Solutions $1,098.",
     "donut-segment labels"),
    ("JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", 26,
     "What was Johnson & Johnson's MedTech segment adjusted income before tax in Q4 2022 (in $ billions)?",
     "$1.7 billion",
     "Stacked bar 'Adjusted Income Before Tax by Segment' Q4 2022 ($7.4B total): Pharmaceutical $5.0, MedTech $1.7, Consumer Health $0.8, unallocated ($0.2). The table on the page gives only % to sales.",
     "legend colour (teal = MedTech) and stacked-segment position"),
]


# Cross-document duplicates found by data/scripts/chart_dup_check.py (run 2):
# pages in ANOTHER pdf that state the same value with the same meaning.
# Stored in evidence_pages as {"doc", "page"} objects (ints = pages of q["doc"]).
CHART_EXTRA_PAGES = {
    # Verizon 10-K segment note: "Total Wireless service revenue ... 2021 $68,469" (millions) = $68.5B
    2: [{"doc": "VERIZON_2022_10K.pdf", "page": 102}],
    # AES 10-K: recourse debt table (3.30% note, final maturity 2025, $900), the
    # principal-due schedule (2025: 900), and Schedule I "Future maturities of recourse debt" (2025: 900)
    8: [
        {"doc": "AES_2022_10K.pdf", "page": 166},
        {"doc": "AES_2022_10K.pdf", "page": 167},
        {"doc": "AES_2022_10K.pdf", "page": 218},
    ],
}


# Extra evidence pages for FinanceBench questions. Ints = 1-indexed pages of the question's
# own doc; {"doc", "page"} = a page in another PDF of the same company. Gold answers unchanged.
# Rule (as for chart_02/08): a page is added only if it states the gold answer's key values
# for the same item and period, or, for an answer computed from several gold pages, one of
# those inputs exactly as a listed gold page does. REPORT_STEP4.md lists every page checked.
FB_EXTRA_PAGES = {
    # run 3: Boeing effective tax rate. p24's "selected GAAP results" table states it directly
    # ("Effective income tax rate (0.6)% 2022, 14.8% 2021"); FinanceBench lists only p55.
    "financebench_id_00585": [24],
    # run 4 (pages readers answered correctly from without any listed gold page in context):
    # Verizon capital intensity (assets / revenue): p21 (MD&A) and p54 (income statement) state
    # FY2022 operating revenues $136,835M, the same input gold p23 gives.
    "financebench_id_00215": [21, 54],
    # MGM: p3 states Las Vegas Strip Adjusted Property EBITDAR $3.1B of consolidated $3.5B (~90%).
    "financebench_id_00382": [3],
    # AMD segment growth: p43 states Data Center +64%, Gaming +21%, Client -10%, Embedded up.
    "financebench_id_00563": [43],
    # Amcor gross margin: p29 (MD&A) states gross profit 2,725 (18.5%) vs 2,820 (19.4%).
    "financebench_id_00684": [29],
    # AMD customer concentration: p69 states Customer A = 16% of FY2022 net revenue.
    "financebench_id_00757": [69],
    # J&J growth: Q4 deck p21 (full-year sales $94.9B, reported +1.3%) and p38 (sales $94,943M
    # vs $93,775M, +1.3%).
    "financebench_id_00956": [
        {"doc": "JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", "page": 21},
        {"doc": "JOHNSON_JOHNSON_2022Q4_PRESENTATION.pdf", "page": 38},
    ],
    # AMD products: p60 (Note 1) lists the full product set (CPUs, GPUs, APUs, chipsets,
    # semi-custom SoC and services, DPUs, FPGAs, Adaptive SoC).
    "financebench_id_00995": [60],
    # Amcor industry: p30 and p55 repeat "a global leader in developing and producing
    # responsible packaging ...".
    "financebench_id_01148": [30, 55],
    # AmEx effective tax rate: p49 states "21.6 percent and 24.6 percent for 2022 and 2021".
    "financebench_id_01351": [49],
    # AES ROA: p84 (selected financial data) states net loss attributable to AES $(546)M and
    # total assets $38,363M (2022) and $32,963M (2021), every input of the gold's ratio.
    "financebench_id_10420": [84],
}


def also_in_10k(i: int) -> str:
    """run 2b: chart_02 and chart_08 stay type chart, but their tag_reason says where else the value is."""
    extra = CHART_EXTRA_PAGES.get(i, [])
    if not extra:
        return ""
    doc = extra[0]["doc"]
    assert all(e["doc"] == doc for e in extra)
    pages = ", ".join(str(e["page"]) for e in extra)
    return (f" The same value also appears in the company's 10-K ({doc}, "
            f"page{'s' if len(extra) > 1 else ''} {pages}; listed in evidence_pages), "
            "so it is chart-only on this slide but not in the corpus.")


def main():
    subset = json.load(open(ROOT / "data/financebench_subset.json"))
    missing = [q["financebench_id"] for q in subset if q["financebench_id"] not in FB_TAGS]
    assert not missing, f"untagged: {missing}"

    out = []
    for q in subset:
        typ, check, reason = FB_TAGS[q["financebench_id"]]
        pages = []
        for e in q["evidence"]:
            if e["page_1idx"] not in pages:
                pages.append(e["page_1idx"])
        for p in FB_EXTRA_PAGES.get(q["financebench_id"], []):
            if p not in pages:
                pages.append(p)
        out.append(
            {
                "id": "fb_" + q["financebench_id"].rsplit("_", 1)[1],
                "source": "financebench",
                "question": q["question"],
                "answer": q["answer"],
                "doc": q["doc_name"] + ".pdf",
                "page": pages[0],
                "type": typ,
                "evidence_text": "\n\n---\n\n".join(e["evidence_text"] for e in q["evidence"]),
                "needs_human_check": check,
                "tag_reason": reason,
                # extras
                "evidence_pages": pages,
                "financebench_id": q["financebench_id"],
            }
        )
    for i, (doc, page, question, answer, ev, how) in enumerate(CHARTS, 1):
        out.append(
            {
                "id": f"chart_{i:02d}",
                "source": "custom_chart",
                "question": question,
                "answer": answer,
                "doc": doc,
                "page": page,
                "type": "chart",
                "evidence_text": ev,
                "needs_human_check": True,
                "tag_reason": CHART_REASON.format(how=how) + also_in_10k(i),
                "evidence_pages": [page] + CHART_EXTRA_PAGES.get(i, []),
                "financebench_id": None,
            }
        )
    ids = [q["id"] for q in out]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for q in out:
        assert (ROOT / "data/pdfs" / q["doc"]).exists(), q["doc"]
    json.dump(out, open(ROOT / "data/questions.json", "w"), indent=2, ensure_ascii=False)
    print(f"wrote {len(out)} questions")


if __name__ == "__main__":
    main()
