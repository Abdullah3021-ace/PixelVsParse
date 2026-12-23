"""Select the FinanceBench subset and verify the page-number convention.

Usage:
    .venv/bin/python data/scripts/financebench_subset.py \
        --fb-data scratch/financebench_repo/repo/data \
        --pdf-dir data/pdfs \
        --out data/financebench_subset.json \
        --check-out data/page_check.json

For every evidence item, text is extracted (PyMuPDF) from physical pages
p-1 .. p+2 (1-indexed), where p is FinanceBench's `evidence_page_num`. Each
candidate page is scored by word-8-gram overlap with the evidence text and with
`evidence_text_full_page`. The offset with the best score tells us whether the
stated number is 0-indexed (best at physical page p+1) or 1-indexed (best at p).
"""

import argparse
import json
import re
from pathlib import Path

import pymupdf

SELECTED = [
    "AMD_2022_10K",
    "AMERICANEXPRESS_2022_10K",
    "BOEING_2022_10K",
    "AMCOR_2023_10K",
    "ULTABEAUTY_2023Q4_EARNINGS",
    "VERIZON_2022_10K",
    "JOHNSON_JOHNSON_2022_10K",
    "BESTBUY_2023_10K",
    "MGMRESORTS_2022Q4_EARNINGS",
    "AES_2022_10K",
]

N = 8  # n-gram size for overlap scoring


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def ngrams(ws: list[str], n: int = N) -> set[tuple]:
    if len(ws) < n:
        return {tuple(ws)} if ws else set()
    return {tuple(ws[i : i + n]) for i in range(len(ws) - n + 1)}


def overlap(needle: str, hay_ngrams: set[tuple]) -> float:
    ng = ngrams(words(needle))
    if not ng:
        return 0.0
    return len(ng & hay_ngrams) / len(ng)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fb-data", required=True)
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check-out", required=True)
    args = ap.parse_args()

    fb = Path(args.fb_data)
    qs = [json.loads(l) for l in open(fb / "financebench_open_source.jsonl")]
    docinfo = {}
    for l in open(fb / "financebench_document_information.jsonl"):
        d = json.loads(l)
        docinfo[d["doc_name"]] = d

    selected = [q for q in qs if q["doc_name"] in SELECTED]
    page_cache: dict[tuple[str, int], set] = {}
    doc_pages: dict[str, int] = {}

    def page_ngrams(doc: str, phys1: int) -> set | None:
        """Word n-grams of physical page `phys1` (1-indexed); None if out of range."""
        if doc not in doc_pages:
            with pymupdf.open(Path(args.pdf_dir) / f"{doc}.pdf") as pdf:
                doc_pages[doc] = pdf.page_count
                for i, page in enumerate(pdf):
                    page_cache[(doc, i + 1)] = ngrams(words(page.get_text()))
        if phys1 < 1 or phys1 > doc_pages[doc]:
            return None
        return page_cache[(doc, phys1)]

    checks = []
    for q in selected:
        for ei, ev in enumerate(q["evidence"]):
            doc = ev["doc_name"]
            p = int(ev["evidence_page_num"])
            scores = {}
            for off in (-1, 0, 1, 2):
                ng = page_ngrams(doc, p + off)
                if ng is None:
                    continue
                scores[off] = {
                    "evidence_text": round(overlap(ev["evidence_text"], ng), 3),
                    "full_page": round(overlap(ev["evidence_text_full_page"], ng), 3),
                }
            # Rank by evidence_text overlap, then full_page overlap
            best_off = max(
                scores, key=lambda o: (scores[o]["evidence_text"], scores[o]["full_page"])
            )
            checks.append(
                {
                    "financebench_id": q["financebench_id"],
                    "evidence_index": ei,
                    "doc": doc,
                    "stated_page_num": p,
                    "best_offset": best_off,
                    "best_physical_page_1idx": p + best_off,
                    "scores_by_offset": {str(k): v for k, v in scores.items()},
                }
            )

    json.dump(checks, open(args.check_out, "w"), indent=2)

    out = []
    for q in selected:
        evs = []
        for ei, ev in enumerate(q["evidence"]):
            c = next(
                c
                for c in checks
                if c["financebench_id"] == q["financebench_id"] and c["evidence_index"] == ei
            )
            evs.append(
                {
                    "page_stated": ev["evidence_page_num"],
                    "page_1idx": c["best_physical_page_1idx"],
                    "evidence_text": ev["evidence_text"],
                }
            )
        d = docinfo[q["doc_name"]]
        out.append(
            {
                "financebench_id": q["financebench_id"],
                "doc_name": q["doc_name"],
                "company": q["company"],
                "gics_sector": d["gics_sector"],
                "doc_type": d["doc_type"],
                "doc_pages": doc_pages[q["doc_name"]],
                "question": q["question"],
                "answer": q["answer"],
                "question_type": q["question_type"],
                "question_reasoning": q["question_reasoning"],
                "justification": q["justification"],
                "evidence": evs,
            }
        )
    json.dump(out, open(args.out, "w"), indent=2)
    print(f"{len(out)} questions, {len(checks)} evidence items checked")


if __name__ == "__main__":
    main()
