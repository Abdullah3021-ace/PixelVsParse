"""Cross-document duplicate check for the 16 custom chart questions.

For each chart answer, search the PyMuPDF text layer of every OTHER PDF in
data/pdfs/ for the answer value (several number formats), and print each hit
with surrounding context so a human (or the report) can judge whether it is the
same value with the same meaning.

Writes data/chart_dup_hits.json (all raw hits with context). The judgement of
which hits are true duplicates is recorded in build_questions.py (CHART_EXTRA).
"""

import json
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
PDFS = ROOT / "data/pdfs"

# id -> (list of regexes for the value, list of keywords at least one of which must be near)
PATTERNS = {
    "chart_01": ([r"\b27\.6\b", r"\b27,6\d\d\b"], ["service", "other"]),
    "chart_02": ([r"\b68\.5\b", r"\b68,5\d\d\b"], ["wireless service"]),
    "chart_03": ([r"\b22\s?%"], ["storage", "backlog"]),
    "chart_04": ([r"\b55\s?%"], ["construction", "backlog"]),
    "chart_05": ([r"\b11\.2\b"], ["caiso", "california"]),
    "chart_06": ([r"\b2\.8\b"], ["ppa", "signed", "2019"]),
    "chart_07": ([r"\b749\b"], ["subsidiar", "invest"]),
    "chart_08": ([r"\b900\b"], ["recourse", "2025", "matur"]),
    "chart_09": ([r"\b4,975\b", r"\b4\.97?5?\b"], ["utilit", "non-recourse"]),
    "chart_10": ([r"\b3,6\d\d\b", r"\b3\.6\b"], ["recourse"]),
    "chart_11": ([r"\b5\.7\b", r"\b5,7\d\d\b"], ["adjusted", "earnings", "net earnings"]),
    "chart_12": ([r"\b27\.0\b", r"\b2[67],9?\d\d\d?\b"], ["adjusted"]),
    "chart_13": ([r"\b370\b"], ["oral care"]),
    "chart_14": ([r"\b4,118\b"], ["immunology"]),
    "chart_15": ([r"\b1,145\b"], ["vision"]),
    "chart_16": ([r"\b1\.7\b", r"\b1,7\d\d\b"], ["medtech", "medical devices"]),
}
WINDOW = 300  # chars each side used for the keyword test and printed context


def main():
    qs = {q["id"]: q for q in json.load(open(ROOT / "data/questions.json"))}
    texts = {}
    for pdf in sorted(PDFS.glob("*.pdf")):
        doc = pymupdf.open(pdf)
        texts[pdf.name] = [p.get_text() for p in doc]
    out = {}
    for cid, (regexes, keywords) in PATTERNS.items():
        q = qs[cid]
        hits = []
        for name, pages in texts.items():
            if name == q["doc"]:
                continue  # within-deck check was done in the setup run
            for pi, t in enumerate(pages):
                flat = re.sub(r"\s+", " ", t)
                for rx in regexes:
                    for m in re.finditer(rx, flat):
                        ctx = flat[max(0, m.start() - WINDOW): m.end() + WINDOW]
                        if any(k in ctx.lower() for k in keywords):
                            hits.append({
                                "doc": name,
                                "page": pi + 1,
                                "match": m.group(0),
                                "context": flat[max(0, m.start() - 160): m.end() + 160],
                            })
        # dedupe same doc/page/match
        seen, uniq = set(), []
        for h in hits:
            key = (h["doc"], h["page"], h["match"])
            if key not in seen:
                seen.add(key)
                uniq.append(h)
        out[cid] = {"answer": q["answer"], "question": q["question"], "hits": uniq}
        print(f"\n=== {cid}  answer={q['answer']}  ({len(uniq)} candidate hits)")
        for h in uniq[:40]:
            print(f"  - {h['doc']} p{h['page']} [{h['match']}]: …{h['context']}…")
    json.dump(out, open(ROOT / "data/chart_dup_hits.json", "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
