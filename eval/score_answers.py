"""Run 3: score the judged answers, numeric cross-check, samples and examples.

    .venv/bin/python -m eval.score_answers

Reads results/answers/reader_<M>.jsonl and judged_<M>.jsonl (company-filter setting),
writes results/answer_metrics.json, results/answer_summary.md and
results/examples/answer_<id>.md. Works on partial data: a method with fewer than 60
answers, or none judged, is marked as such.

Numeric cross-check (independent of the judge): numbers are pulled from the gold answer
(G) and from the reader's answer (R), ignoring years (1990-2035 written as bare 4-digit
integers), page references, and numbers glued to letters (4Q, FY2022, 10-K). Two numbers
match if their absolute values agree (sign conventions are ignored) after unit scaling
(thousand / million / billion; also compared unscaled), within half a unit of the
coarser one's last digit or 0.5%, whichever is larger. Verdict:
    match       every gold number has a match in the answer
    some        some but not all gold numbers matched
    none        no gold number matched (the answer has numbers or text, just not these)
    no answer   the reader said NOT FOUND
    n/a         the gold answer has no numbers
A disagreement with the judge: match vs WRONG/PARTIAL/NOT_FOUND, none vs CORRECT/PARTIAL,
no answer vs anything but NOT_FOUND, or the judge saying NOT_FOUND for a real answer.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter

from eval.answers import ANSWER_METHODS, OUT
from eval.score_retrieval import ROOT, TYPES
from methods import common

LABELS = ["CORRECT", "PARTIAL", "WRONG", "NOT_FOUND"]
SCALES = {"thousand": 1e3, "k": 1e3, "million": 1e6, "mn": 1e6, "mm": 1e6, "m": 1e6,
          "billion": 1e9, "bn": 1e9, "b": 1e9}
NUM = re.compile(
    r"(?<![A-Za-z0-9.,])(?P<neg>[-−–(])?\s?\$?\s?(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?P<dec>\.\d+)?\)?"
    r"(?:\s?(?P<unit>%|percent|thousand|million|billion|bn|mn|mm|times|[kKmMbBx])(?![A-Za-z]))?(?![A-Za-z0-9]|\.\d)")


def numbers(text: str) -> list[dict]:
    out = []
    for m in NUM.finditer(text or ""):
        raw = m.group(0)
        before = text[max(0, m.start() - 6):m.start()].lower()
        if "page" in before or "p." in before[-3:]:
            continue
        i, d, unit = m.group("int"), m.group("dec") or "", (m.group("unit") or "").lower()
        val = float(i.replace(",", "") + d)
        if not d and "," not in i and not unit and "$" not in raw and 1990 <= val <= 2035:
            continue  # a year
        out.append({"v": abs(val), "dec": len(d) - 1 if d else 0, "scale": SCALES.get(unit, 1.0),
                    "pct": unit in ("%", "percent"), "raw": raw.strip()})
    return out


def num_match(a: dict, g: dict) -> bool:
    for sa, sg in {(a["scale"], g["scale"]), (1.0, 1.0)}:
        x, y = a["v"] * sa, g["v"] * sg
        tol = max(0.005 * abs(y), 0.5 * 10 ** (-a["dec"]) * sa, 0.5 * 10 ** (-g["dec"]) * sg)
        if abs(x - y) <= tol + 1e-12:
            return True
    return False


def numeric_verdict(gold_answer: str, answer: str, not_found: bool) -> tuple[str, list, list]:
    G, R = numbers(gold_answer), numbers(answer)
    if not_found:
        return "no answer", G, R
    if not G:
        return "n/a", G, R
    hit = [any(num_match(r, g) for r in R) for g in G]
    v = "match" if all(hit) else ("some" if any(hit) else "none")
    return v, G, R


def disagrees(v: str, label: str) -> bool:
    if label == "NOT_FOUND":
        return v != "no answer"
    return (v == "match" and label in ("WRONG", "PARTIAL")) or (v == "none" and label in ("CORRECT", "PARTIAL")) \
        or v == "no answer"


def load(kind: str) -> dict[str, list[dict]]:
    out = {}
    for m in ANSWER_METHODS:
        f = OUT / f"{kind}_{m}.jsonl"
        if f.exists():
            out[m] = [json.loads(l) for l in open(f)]
    return out


def pct(n, d):
    return "–" if not d else f"{100 * n / d:.0f}%"


def apply_overrides(judged: dict) -> list[dict]:
    """results/label_overrides.json (run 4): hand rulings on judge labels. The row keeps the
    judge's own label in judge_label; metrics use label."""
    f = ROOT / "results" / "label_overrides.json"
    if not f.exists():
        return []
    applied = []
    rows = {(m, r["id"]): r for m, rs in judged.items() for r in rs}
    for o in json.load(open(f))["overrides"]:
        r = rows[(o["method"], o["id"])]
        assert o["label"] in LABELS
        r["judge_label"], r["label"], r["override_reason"] = r["label"], o["label"], o["reason"]
        applied.append({"method": o["method"], "id": o["id"], "judge_label": r["judge_label"], "label": o["label"]})
    return applied


def refresh_gold_context(qs: dict, *groups: dict):
    """context_has_gold against the current evidence_pages (run 4 added pages)."""
    from eval.score_retrieval import gold
    for g in groups:
        for rs in g.values():
            for r in rs:
                r["context_has_gold"] = bool({(c["doc"], int(c["page"])) for c in r["context"]} & gold(qs[r["id"]]))


def main():
    qs = {q["id"]: q for q in common.load_questions()}
    reader, judged = load("reader"), load("judged")
    refresh_gold_context(qs, reader, judged)
    overrides = apply_overrides(judged)
    status = json.load(open(OUT / "reader_status.json")) if (OUT / "reader_status.json").exists() else {}
    metrics = {"methods": {}, "numeric": {}, "disagreements": [], "correct_without_gold_context": {},
               "overrides": overrides}

    # numeric check on every answer we have (judged or not)
    for m, rows in reader.items():
        jl = {r["id"]: r.get("judge_label", r["label"]) for r in judged.get(m, [])}  # the judge's own label
        verdicts = Counter()
        for r in rows:
            v, G, R = numeric_verdict(r["gold_answer"], r["answer"], r["not_found"])
            verdicts[v] += 1
            lab = jl.get(r["id"])
            if lab and disagrees(v, lab):
                metrics["disagreements"].append({"method": m, "id": r["id"], "type": r["type"], "label": lab,
                                                 "numeric": v, "gold": r["gold_answer"], "answer": r["answer"],
                                                 "gold_numbers": [x["raw"] for x in G], "answer_numbers": [x["raw"] for x in R]})
        metrics["numeric"][m] = {"n": len(rows), **verdicts}

    # judge metrics
    for m, rows in judged.items():
        mm = {"answered": len(reader.get(m, [])), "judged": len(rows),
              "complete": status.get("methods", {}).get(m, {}).get("complete", False) and len(rows) == 60}
        for split in ["all"] + TYPES:
            sub = [r for r in rows if split == "all" or r["type"] == split]
            c = Counter(r["label"] for r in sub)
            mm[split] = {"n": len(sub), **{lab: c.get(lab, 0) for lab in LABELS}, "UNPARSED": c.get("UNPARSED", 0)}
        no_gold = [r for r in rows if not r["context_has_gold"]]
        mm["context_has_gold"] = sum(r["context_has_gold"] for r in rows)
        mm["correct_without_gold_context"] = [
            {"id": r["id"], "type": r["type"], "answer": r["answer"], "source": r["source"],
             "context": [f"{c['doc']} p{c['page']}" for c in r["context"]]}
            for r in no_gold if r["label"] == "CORRECT"]
        mm["labels_when_gold_in_context"] = dict(Counter(r["label"] for r in rows if r["context_has_gold"]))
        mm["labels_when_gold_not_in_context"] = dict(Counter(r["label"] for r in no_gold))
        mm["usd_reader"] = round(sum(r["usd"] for r in reader.get(m, [])), 4)
        mm["usd_judge"] = round(sum(r.get("judge_usd", 0) for r in rows), 4)
        metrics["methods"][m] = mm

    # 15 random judged answers across methods (fixed seed)
    pool = [r for m in ANSWER_METHODS for r in judged.get(m, [])]
    rng = random.Random(0)
    sample = rng.sample(pool, min(15, len(pool)))
    metrics["judge_sample"] = [{"method": r["method"], "id": r["id"], "question": r["question"], "gold": r["gold_answer"],
                                "answer": r["answer"], "label": r.get("judge_label", r["label"]), "final_label": r["label"],
                                "reason": r["judge_reason"]} for r in sample]
    metrics["examples"] = write_examples(judged, qs)
    json.dump(metrics, open(ROOT / "results" / "answer_metrics.json", "w"), indent=2, ensure_ascii=False)
    write_summary(metrics, reader, judged, status)


PIXELS = ("C1", "C2", "D")


def pick_examples(judged: dict, qs: dict) -> list[tuple[str, str]]:
    """(id, why) for up to 3 answer-level examples, chosen by fixed rules in question order:
    1. a chart question a pixel method (C1/C2/D) gets CORRECT and A gets WRONG (else NOT_FOUND);
    2. a table question A gets CORRECT and a pixel method gets WRONG (else NOT_FOUND);
    3. a question E gets CORRECT and neither B nor C2 does."""
    # picked on the judge's own labels (run 4), so label overrides don't move the examples
    lab = {m: {r["id"]: r.get("judge_label", r["label"]) for r in rows} for m, rows in judged.items()}
    if not all(len(lab.get(m, {})) == 60 for m in ("A", "B", "C2", "E")):
        return []
    picks = []
    for want in ("WRONG", "NOT_FOUND"):
        c = [i for i, q in qs.items() if q["type"] == "chart" and lab["A"].get(i) == want
             and any(lab.get(m, {}).get(i) == "CORRECT" for m in PIXELS)]
        if c:
            picks.append((c[0], f"chart: pixels right, text {want.lower().replace('_', ' ')}"))
            break
    for want in ("WRONG", "NOT_FOUND"):
        c = [i for i, q in qs.items() if q["type"] == "table" and lab["A"].get(i) == "CORRECT"
             and any(lab.get(m, {}).get(i) == want for m in PIXELS)]
        if c:
            picks.append((c[0], f"table: text right, pixels {want.lower().replace('_', ' ')}"))
            break
    c = [i for i in qs if lab["E"].get(i) == "CORRECT" and lab["B"].get(i) != "CORRECT" and lab["C2"].get(i) != "CORRECT"]
    if c:
        picks.append((c[0], "E right, B and C2 not"))
    else:
        # Fallback (added in run 3 after rule 3 matched nothing): E right where its pixel
        # input C2 is not. Cases where E beats B are mostly charts, which example 1 covers.
        c = [i for i in qs if lab["E"].get(i) == "CORRECT" and lab["C2"].get(i) != "CORRECT"]
        if c:
            picks.append((c[0], "no question has E right with both B and C2 wrong; "
                                "E right where C2 is not (B is right)"))
    return picks


def write_examples(judged: dict, qs: dict) -> list[dict]:
    out = []
    rows = {m: {r["id"]: r for r in rs} for m, rs in judged.items()}
    for qid, why in pick_examples(judged, qs):
        q = qs[qid]
        from eval.score_retrieval import gold as gold_pages
        g = gold_pages(q)
        L = [f"# {qid} ({q['type']}): {why}", "", f"**Question:** {q['question']}", "", f"**Gold answer:** {q['answer']}", "",
             f"**Gold pages:** {', '.join(f'{d} p{p}' for d, p in sorted(g))}", "",
             "Company-filter setting; the reader saw each method's top-5 pages (ORACLE: the gold pages). "
             "✓ = a gold page.", "",
             "| Method | context (rank order) | answer | source cited | judge |", "|---|---|---|---|---|"]
        for m in ANSWER_METHODS:
            r = rows.get(m, {}).get(qid)
            if not r:
                L.append(f"| {m} | – | (not answered) | | |")
                continue
            ctx = ", ".join(f"{c['doc'].replace('.pdf', '')} p{c['page']}{' ✓' if (c['doc'], c['page']) in g else ''}"
                            + (" (crop)" if c["kind"] == "crop+summary" else "") for c in r["context"])
            esc = lambda t: (t or "").replace("|", "\\|").replace("\n", " ")
            ov = f" (override; judge said {r['judge_label']})" if r.get("judge_label") not in (None, r["label"]) else ""
            L.append(f"| {m} | {esc(ctx)} | {esc(r['answer'])} | {esc(r['source'])} | **{r['label']}**{ov}: {esc(r['judge_reason'])} |")
        img = ROOT / "results" / "examples" / f"{qid}.png"
        if img.exists():
            L += ["", f"Retrieval image: [{qid}.png]({qid}.png)"]
        path = ROOT / "results" / "examples" / f"answer_{qid}.md"
        path.write_text("\n".join(L) + "\n")
        out.append({"id": qid, "why": why, "file": str(path.relative_to(ROOT))})
    return out


def write_summary(metrics, reader, judged, status):
    L = ["# Answer accuracy (company-filter setting)", ""]
    top = status.get("top")
    L.append(f"Reader: claude-sonnet-5-6 on each method's top {top} company-filter results (ORACLE: the gold pages). "
             "Judge: claude-sonnet-5-6, labels CORRECT / PARTIAL / WRONG / NOT_FOUND.")
    L += ["", "## Coverage", "", "| Method | answered | judged |", "|---|---:|---:|"]
    for m in ANSWER_METHODS:
        L.append(f"| {m} | {len(reader.get(m, []))}/60 | {len(judged.get(m, []))}/60 |")
    if metrics["methods"]:
        for split in ["all"] + TYPES:
            L += ["", f"## {'Overall' if split == 'all' else split.capitalize() + ' questions'}", "",
                  "| Method | n | correct | partial | wrong | not found |", "|---|---:|---:|---:|---:|---:|"]
            for m, mm in metrics["methods"].items():
                s = mm[split]
                n = s["n"]
                L.append(f"| {m}{'' if mm['complete'] else ' (partial)'} | {n} | {pct(s['CORRECT'], n)} | "
                         f"{pct(s['PARTIAL'], n)} | {pct(s['WRONG'], n)} | {pct(s['NOT_FOUND'], n)} |")
        L += ["", "## Counts (correct / partial / wrong / not found)", "",
              "| Method | all (60) | text (19) | table (25) | chart (16) |", "|---|---|---|---|---|"]
        for m, mm in metrics["methods"].items():
            L.append(f"| {m} | " + " | ".join(
                " / ".join(str(mm[s][lab]) for lab in LABELS) for s in ["all"] + TYPES) + " |")
        L += ["", "## Gold page in context vs not", "",
              "| Method | gold in context | labels when in context | labels when not in context | correct without gold in context |",
              "|---|---:|---|---|---|"]
        fmt = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items(), key=lambda kv: LABELS.index(kv[0]) if kv[0] in LABELS else 9))
        for m, mm in metrics["methods"].items():
            cw = mm["correct_without_gold_context"]
            L.append(f"| {m} | {mm['context_has_gold']} | {fmt(mm['labels_when_gold_in_context'])} | "
                     f"{fmt(mm['labels_when_gold_not_in_context']) or '–'} | {len(cw)}"
                     + (f": {', '.join(c['id'] for c in cw)}" if cw else "") + " |")
    else:
        L += ["", "No answers judged yet (see the coverage table)."]
    esc = lambda t: (t or "").replace("|", "\\|").replace("\n", " ")
    if metrics.get("overrides"):
        L += ["", "## Label overrides (results/label_overrides.json)", "",
              "Metrics above use the final label; the judge check below uses the judge's own label.", "",
              "| method | id | judge label | final label |", "|---|---|---|---|"]
        L += [f"| {o['method']} | {o['id']} | {o['judge_label']} | {o['label']} |" for o in metrics["overrides"]]
    if metrics["judge_sample"]:
        L += ["", "## Judge check: 15 random judged answers (seed 0)", "",
              "| # | method | id | question | gold | answer | judge label |", "|---:|---|---|---|---|---|---|"]
        for n, s in enumerate(metrics["judge_sample"], 1):
            fl = f" (final: {s['final_label']})" if s.get("final_label") not in (None, s["label"]) else ""
            L.append(f"| {n} | {s['method']} | {s['id']} | {esc(s['question'])} | {esc(s['gold'])} | "
                     f"{esc(s['answer']) or 'NOT FOUND'} | {s['label']}{fl} |")
    if judged:
        L += ["", f"## Judge vs numeric cross-check disagreements ({len(metrics['disagreements'])})", "",
              "| method | id | type | judge | numeric | gold numbers | answer numbers |", "|---|---|---|---|---|---|---|"]
        for d in metrics["disagreements"]:
            L.append(f"| {d['method']} | {d['id']} | {d['type']} | {d['label']} | {d['numeric']} | "
                     f"{esc(', '.join(d['gold_numbers']))} | {esc(', '.join(d['answer_numbers']))} |")
    if metrics["examples"]:
        L += ["", "## Examples", ""] + [f"- [{e['id']}]({e['file'].replace('results/', '')}): {e['why']}"
                                         for e in metrics["examples"]]
    L += ["", "## Numeric cross-check verdicts (all answers, judged or not)", "",
          "| Method | n | match | some | none | no answer | n/a |", "|---|---:|---:|---:|---:|---:|---:|"]
    for m, v in metrics["numeric"].items():
        L.append(f"| {m} | {v['n']} | {v.get('match', 0)} | {v.get('some', 0)} | {v.get('none', 0)} | "
                 f"{v.get('no answer', 0)} | {v.get('n/a', 0)} |")
    (ROOT / "results" / "answer_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
