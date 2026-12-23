"""Retrieval-only evaluation for every method.

Two settings (run 2b):
    open corpus     every method searches all 13 PDFs      -> results/retrieval/<method>.jsonl
    company filter  every method searches only the PDFs of the question's company
                    (common.company_docs: deck + 10-K for AES, J&J, Verizon; the one
                    filing otherwise), filtered before ranking, same indexes
                                                           -> results/retrieval/company_filter/<method>.jsonl

Run one method, both settings in one process:
    .venv/bin/python -m eval.score_retrieval --method A
    .venv/bin/python -m eval.score_retrieval --method B
    .venv/bin/python -m eval.score_retrieval --method C1
    .venv/bin/python -m eval.score_retrieval --method C2
    .venv-colpali/bin/python -m eval.score_retrieval --method D
    .venv/bin/python -m eval.score_retrieval --method E   # run 3: RRF of B's and C2's stored rankings

Each row stores the method's top-20 `ranking` (run 3; E fuses B's and C2's) and its
top-5 `hits` (= ranking[:5]; every method's top-k is a prefix of its top-20).

After evidence pages change, refresh the stored gold without re-retrieving (run 4):
    .venv/bin/python -m eval.score_retrieval --regold --summarize

Score everything that has results files (writes results/retrieval_summary.md and
results/retrieval_metrics.json, both settings):
    .venv/bin/python -m eval.score_retrieval --summarize

Gold pages: a question's evidence_pages. An int is a 1-indexed page of q["doc"];
a {"doc", "page"} object is a page in another PDF that states the same value
(cross-document duplicates, added in run 2). Empty -> fall back to q["page"].
Metrics:
    hit@1     top-ranked page is a gold page (right doc + right page)
    hit@5     any of the top 5 pages is a gold page
    doc hit@5 any of the top 5 pages is from a gold document
"""

from __future__ import annotations

import argparse
import importlib
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / "retrieval"
INDEX = ROOT / "indexes"
SETTINGS = {  # name -> (results dir, label)
    "open": (RES, "Open corpus (all 13 PDFs)"),
    "company": (RES / "company_filter", "Company filter (only the question's company's PDFs)"),
}

# name -> (file stem, module, function, label)
METHODS = {
    "A": ("A_text_rag", "methods.text_rag.text_rag", "retrieve", "A: text RAG"),
    "B": ("B_detect_summarize", "methods.detect_summarize.detect_summarize", "retrieve", "B: detect + summarize"),
    "C1": ("C1_pixelrag", "methods.pixelrag.pixelrag_c", "retrieve_c1", "C1: PixelRAG (base)"),
    "C2": ("C2_pixelrag_lora", "methods.pixelrag.pixelrag_c", "retrieve_c2", "C2: PixelRAG + paper LoRA"),
    "D": ("D_colqwen", "methods.colpali.colqwen", "retrieve", "D: ColQwen2.5"),
    "E": ("E_hybrid_rrf", "methods.hybrid.hybrid", "retrieve", "E: hybrid, RRF of B + C2"),
}
RANK_K = 20  # depth of the stored ranking (E fuses B's and C2's top 20)
TYPES = ["text", "table", "chart"]


def gold(q: dict) -> set[tuple[str, int]]:
    out = set()
    for e in q.get("evidence_pages") or []:
        if isinstance(e, dict):
            out.add((e["doc"], int(e["page"])))
        else:
            out.add((q["doc"], int(e)))
    return out or {(q["doc"], int(q["page"]))}


def run_method(name: str, k: int = 5, settings=("open", "company")):
    from methods import common

    if name == "E":
        return run_fused(k=k, settings=settings)

    stem, mod, fn, _ = METHODS[name]
    retrieve = getattr(importlib.import_module(mod), fn)
    qs = json.load(open(ROOT / "data" / "questions.json"))
    t0 = time.time()
    retrieve("warm-up query: total revenue in 2022", k=k)  # loads model + index (not timed per query)
    warmup = time.time() - t0
    for setting in settings:
        out = SETTINGS[setting][0] / f"{stem}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w") as f:
            for q in qs:
                docs = common.company_docs(q["doc"]) if setting == "company" else None
                t = time.time()
                ranking = retrieve(q["question"], k=RANK_K, docs=docs)
                dt = time.time() - t
                hits = ranking[:k]
                row = {"id": q["id"], "type": q["type"], "doc": q["doc"], "setting": setting,
                       "gold": sorted([list(g) for g in gold(q)]),
                       "hits": hits, "query_seconds": round(dt, 4), "ranking": ranking}
                if docs is not None:
                    row["searched_docs"] = docs
                    assert all(h["doc"] in docs for h in hits)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{name} [{setting}]: wrote {len(qs)} results to {out.relative_to(ROOT)} (warm-up {warmup:.1f}s)")


def run_fused(k: int = 5, settings=("open", "company")):
    """Method E from the stored top-20 rankings of B and C2 (no models loaded).
    Query time = B's + C2's measured query time + the fusion."""
    from methods import common
    from methods.hybrid import hybrid

    qs = json.load(open(ROOT / "data" / "questions.json"))
    for setting in settings:
        res_dir = SETTINGS[setting][0]
        rows = {}
        for m in ("B", "C2"):
            f = res_dir / f"{METHODS[m][0]}.jsonl"
            rows[m] = {r["id"]: r for r in map(json.loads, open(f))}
            assert all("ranking" in r and len(r["ranking"]) >= min(hybrid.DEPTH, 1) for r in rows[m].values()), \
                f"{m} has no stored ranking: rerun --method {m}"
        out = res_dir / f"{METHODS['E'][0]}.jsonl"
        with open(out, "w") as f:
            for q in qs:
                b, c2 = rows["B"][q["id"]], rows["C2"][q["id"]]
                t = time.time()
                ranking = hybrid.fuse(b["ranking"], c2["ranking"], k=RANK_K)
                dt = time.time() - t
                row = {"id": q["id"], "type": q["type"], "doc": q["doc"], "setting": setting,
                       "gold": sorted([list(g) for g in gold(q)]),
                       "hits": ranking[:k], "query_seconds": round(b["query_seconds"] + c2["query_seconds"] + dt, 4),
                       "ranking": ranking}
                if setting == "company":
                    row["searched_docs"] = common.company_docs(q["doc"])
                    assert all(h["doc"] in row["searched_docs"] for h in ranking)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"E [{setting}]: wrote {len(qs)} results to {out.relative_to(ROOT)} (fused from B and C2)")


def regold(settings=("open", "company")):
    """Rewrite each stored row's "gold" from the current data/questions.json (run 4: evidence
    pages were added). Hits, rankings and timings are left as they are: nothing is re-retrieved."""
    qs = {q["id"]: q for q in json.load(open(ROOT / "data" / "questions.json"))}
    for setting in settings:
        res_dir = SETTINGS[setting][0]
        for name, (stem, _, _, _) in METHODS.items():
            f = res_dir / f"{stem}.jsonl"
            if not f.exists():
                continue
            rows = [json.loads(l) for l in open(f)]
            changed = 0
            for r in rows:
                g = sorted([list(x) for x in gold(qs[r["id"]])])
                changed += g != r["gold"]
                r["gold"] = g
            with open(f, "w") as out:
                out.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
            print(f"{name} [{setting}]: gold rewritten, {changed} of {len(rows)} rows changed")


def score_rows(rows: list[dict]) -> dict:
    def one(r):
        g = {tuple(x) for x in r["gold"]}
        gdocs = {x[0] for x in g}
        hp = [(h["doc"], int(h["page"])) for h in r["hits"][:5]]
        return {
            "hit1": float(bool(hp) and hp[0] in g),
            "hit5": float(any(p in g for p in hp)),
            "dochit5": float(any(p[0] in gdocs for p in hp)),
        }

    per = [dict(one(r), type=r["type"]) for r in rows]
    out = {}
    for split in ["all"] + TYPES:
        sub = [p for p in per if split == "all" or p["type"] == split]
        n = len(sub)
        out[split] = {"n": n, **{m: (sum(p[m] for p in sub) / n if n else None) for m in ["hit1", "hit5", "dochit5"]}}
    return out


def dir_size(paths) -> int:
    tot = 0
    for p in paths:
        p = Path(p)
        if p.is_file():
            tot += p.stat().st_size
        elif p.is_dir():
            tot += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    return tot


def method_costs(name: str, stats: dict) -> dict:
    """Build time, index size and API cost per method (from indexes/build_stats.json + disk)."""
    a = stats.get("A_text_rag", {})
    b = stats.get("B_detect_summarize", {})
    c1 = stats.get("C1_pixelrag", {})
    c2 = stats.get("C2_pixelrag_lora", {})
    d = stats.get("D_colqwen", {})
    ta = INDEX / "text_rag"
    if name == "A":
        return {"build_s": a.get("build_seconds"),
                "index_bytes": dir_size([ta / "chunks.jsonl", ta / "embeddings.npy"]),
                "index_note": "chunk text + fp16 vectors", "api_usd": 0.0}
    if name == "B":
        tb = INDEX / "detect_summarize"
        build = None
        if a.get("build_seconds") is not None:
            build = a["build_seconds"] + (b.get("detect_seconds") or 0) + (b.get("summary_seconds") or 0) + (b.get("summary_embed_seconds") or 0)
        return {"build_s": build,
                "index_bytes": dir_size([ta / "chunks.jsonl", ta / "embeddings.npy", tb / "summaries.jsonl", tb / "summary_embeddings.npy"]),
                "extra_bytes": dir_size([tb / "crops"]), "extra_note": "table/figure crops",
                "index_note": "A's index + summary vectors", "api_usd": b.get("api_usd", 0.0)}
    if name == "C1":
        c1d = INDEX / "pixelrag" / "c1"
        faiss_mb = dir_size([c1d / "index.faiss"]) / 2**20
        return {"build_s": c1.get("build_seconds"),
                "index_bytes": dir_size([c1d / "embeddings", c1d / "metadata.npz", c1d / "articles.json"]),
                "extra_bytes": dir_size([c1d / "tiles", c1d / "index.faiss"]),
                "extra_note": f"200-dpi page JPEGs + {faiss_mb:.0f} MB upstream FAISS file, unused by numpy search",
                "index_note": "fp16 page vectors + metadata", "api_usd": 0.0}
    if name == "C2":
        c2d = INDEX / "pixelrag" / "c2"
        build = None
        if c2.get("embed_seconds") is not None:
            build = c2["embed_seconds"] + (c2.get("merge_seconds") or 0)
        return {"build_s": build, "index_bytes": dir_size([c2d / "embeddings", c2d / "articles.json"]),
                "extra_bytes": dir_size([INDEX / "pixelrag" / "c2_merged_model"]),
                "extra_note": "merged LoRA model copy (page JPEGs shared with C1)",
                "index_note": "fp16 page vectors (reuses C1 renders)", "api_usd": 0.0}
    if name == "E":
        b_cost, c2_cost = method_costs("B", stats), method_costs("C2", stats)
        return {"build_s": None, "index_bytes": (b_cost.get("index_bytes") or 0) + (c2_cost.get("index_bytes") or 0),
                "index_note": "no index of its own: B's + C2's", "api_usd": 0.0}
    if name == "D":
        dd = INDEX / "colpali"
        return {"build_s": d.get("build_seconds"),
                "index_bytes": dir_size([dd / "page_embeddings.pt", dd / "pages.json"]),
                "index_note": "multi-vector page embeddings", "api_usd": 0.0}
    return {}


def fmt_pct(x):
    return "–" if x is None else f"{100 * x:.0f}%"


def fmt_bytes(n):
    if not n:
        return "–"
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024


def fmt_secs(s):
    if s is None:
        return "–"
    return f"{s / 60:.1f} min" if s >= 90 else f"{s:.0f} s"


def method_label(name: str, stats: dict) -> str:
    label = METHODS[name][3]
    if name == "B":
        b = stats.get("B_detect_summarize", {})
        if not b.get("summaries"):
            label = "B: detect only (no summaries: index = A)"
        elif b.get("summaries_partial"):
            label = f"B: detect + summarize ({b['summaries']} of {b.get('detections')} crops summarized)"
    return label


def summarize():
    stats = json.load(open(INDEX / "build_stats.json")) if (INDEX / "build_stats.json").exists() else {}
    metrics = {"open": {}, "company": {}, "costs": {}}
    for setting, (res_dir, _) in SETTINGS.items():
        for name, (stem, _, _, _) in METHODS.items():
            f = res_dir / f"{stem}.jsonl"
            if not f.exists():
                continue
            rows = [json.loads(l) for l in open(f)]
            m = score_rows(rows)
            m["label"] = method_label(name, stats)
            m["avg_query_s"] = sum(r["query_seconds"] for r in rows) / len(rows)
            if setting == "open":  # run 4: how often the top page belongs to another company
                from methods import common
                m["other_company_top1"] = sum(r["hits"][0]["doc"] not in common.company_docs(r["doc"]) for r in rows)
            metrics[setting][name] = m
    for name in metrics["open"]:
        metrics["costs"][name] = dict(method_costs(name, stats), label=method_label(name, stats))
    json.dump(metrics, open(ROOT / "results" / "retrieval_metrics.json", "w"), indent=2)

    first = next(iter(metrics["open"].values()), None)
    n = {t: first[t]["n"] for t in ["all"] + TYPES} if first else {}
    L = ["# Retrieval results (k = 5)", "",
         f"60 questions: {n.get('text')} text, {n.get('table')} table, {n.get('chart')} chart. "
         "A hit = a returned page that is one of the question's evidence pages (right doc + page). "
         "Doc hit@5 = a gold document is anywhere in the top 5.", "",
         "Two settings, same indexes:",
         "- **Open corpus**: every method searches all 13 PDFs (1,456 pages).",
         "- **Company filter**: every method searches only the PDFs of the company the question is about, "
         "filtered before ranking. For AES, J&J and Verizon that is the Q4 2022 deck + the 2022 10-K "
         "(16 chart + 9 FinanceBench questions); for the other 7 companies it is their one filing "
         "(35 FinanceBench questions), so doc hit@5 is trivially 100% for those.", "",
         "## Headline: both settings", "",
         "| Method | open hit@1 | open hit@5 | company hit@1 | company hit@5 |",
         "|---|---:|---:|---:|---:|"]
    for name, m in metrics["open"].items():
        c = metrics["company"].get(name)
        L.append(f"| {m['label']} | {fmt_pct(m['all']['hit1'])} | {fmt_pct(m['all']['hit5'])} | "
                 f"{fmt_pct(c['all']['hit1']) if c else '–'} | {fmt_pct(c['all']['hit5']) if c else '–'} |")
    for setting, (_, title) in SETTINGS.items():
        ms = metrics[setting]
        oc = setting == "open"
        L += ["", f"## {title}", "", "### Overall", "",
              "| Method | hit@1 | hit@5 | doc hit@5 | avg query |" + (" top page from another company |" if oc else ""),
              "|---|---:|---:|---:|---:|" + ("---:|" if oc else "")]
        for name, m in ms.items():
            a = m["all"]
            L.append(f"| {m['label']} | {fmt_pct(a['hit1'])} | {fmt_pct(a['hit5'])} | {fmt_pct(a['dochit5'])} | "
                     f"{m['avg_query_s'] * 1000:.0f} ms |" + (f" {m['other_company_top1']} of {a['n']} |" if oc else ""))
        L += ["", "### By question type", "",
              "| Method | text hit@1 | text hit@5 | table hit@1 | table hit@5 | chart hit@1 | chart hit@5 | text doc@5 | table doc@5 | chart doc@5 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for name, m in ms.items():
            L.append(f"| {m['label']} | " + " | ".join(fmt_pct(m[t][k]) for t in TYPES for k in ["hit1", "hit5"])
                     + " | " + " | ".join(fmt_pct(m[t]["dochit5"]) for t in TYPES) + " |")
    L += ["", "## Cost (same for both settings)", "",
          "| Method | build time | index size | + stored images/model | API cost |",
          "|---|---:|---:|---:|---:|"]
    for name, c in metrics["costs"].items():
        extra = fmt_bytes(c.get("extra_bytes")) + (f" ({c['extra_note']})" if c.get("extra_bytes") else "")
        L.append(f"| {c['label']} | {fmt_secs(c.get('build_s'))} | {fmt_bytes(c.get('index_bytes'))} | {extra} | "
                 f"${c.get('api_usd', 0):.2f} |")
    L += ["", "Index size = what search needs (vectors, chunk text, metadata). The next column is what is stored "
          "besides that so the method can return an image (page renders or crops) or, for C2, the merged model.",
          "Build time excludes one-off model downloads. Avg query = encode the question + search, model already loaded.",
          "B's build time = A's build + layout detection (47 min on CPU while C1's build was using the machine; "
          "~0.5 s/page, about 12 min, when run alone) + summarizing (Claude API calls, one at a time) + embedding "
          "the summaries (on MPS while D's build was also running, so slower than alone). "
          "C2's = merging the adapter + embedding (it reuses C1's page renders). "
          "D's = embedding time across both runs (run 2 + run 2b), excluding model load; about 34 min of it is one "
          "64-page part that ran ~9x slower while B's summary embedding shared the GPU (see build_stats.json). "
          "E has no build or index of its own: it fuses B's and C2's rankings, so it needs both of their indexes "
          "(size shown = B + C2) and its query time is B's + C2's."]
    d = stats.get("D_colqwen", {})
    if "D" not in metrics["open"] and d.get("status"):
        L += ["", f"D (ColQwen2.5, {d.get('model')}) was not scored: {d['status']}."]
    (ROOT / "results" / "retrieval_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=list(METHODS))
    ap.add_argument("--setting", choices=["open", "company", "both"], default="both")
    ap.add_argument("--summarize", action="store_true")
    ap.add_argument("--regold", action="store_true",
                    help="rewrite stored gold pages from data/questions.json (no retrieval)")
    args = ap.parse_args()
    if args.regold:
        regold()
    if args.method:
        run_method(args.method, settings=("open", "company") if args.setting == "both" else (args.setting,))
    if args.summarize:
        summarize()
