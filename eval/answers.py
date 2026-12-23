"""Run 3: answer generation, company-filter setting only.

    .venv/bin/python -m eval.answers --dry-run           # token + cost estimate (free: count_tokens + local image math)
    .venv/bin/python -m eval.answers --pilot             # 21 real calls (3 questions x 7 methods) to measure output tokens
    .venv/bin/python -m eval.answers --run [--top 5]     # every method x 60 questions -> results/answers/reader_<M>.jsonl
    .venv/bin/python -m eval.answers --collect           # same output, from the cache only (no API calls)

Reader: claude-sonnet-5-6, the same system prompt and the same message layout for every
method. The reader never sees a method name: each context item is labelled only with its
document file name and page. Context = the method's top-N company-filter results (N = 5,
or 3 if the dry run is over budget), in rank order:

    A       full text layer of each retrieved page
    B       text-chunk hit: full page text; summary hit: the crop image + its summary
    C1/C2/D page image (the 200-dpi render; the API downscales it to its limit)
    E       page image + its text layer
    ORACLE  the gold evidence page(s): image + text layer (upper bound)

Sampling: Sonnet 5.6 rejects `temperature` (400 "Extra inputs are not permitted"), so
none is sent; thinking is adaptive (it can't be turned off on this model) at effort
"medium", the model's default. Each answer is generated once and cached
(eval/llm.py), so reruns are free and return identical text.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path

from PIL import Image

from eval import llm
from eval.score_retrieval import METHODS as RET_METHODS, ROOT, SETTINGS, gold
from methods import common

OUT = ROOT / "results" / "answers"
ANSWER_METHODS = ["A", "B", "C1", "C2", "D", "E", "ORACLE"]
BUDGET_USD = 25.0          # reader + judge combined (brief)
JUDGE_RESERVE_USD = 3.0    # kept back for the judge when the reader runs
MAX_TOKENS = 16000         # room for adaptive thinking + a short answer
EFFORT = "medium"
WORKERS = 6

SYSTEM = """You answer questions about companies' financial documents (annual reports, earnings presentations and earnings releases).

Use only the context in the user's message. Do not use outside knowledge.

Reply in exactly this format:
Answer: <a short answer, with units>
Source: <document file name>, page <number> (list each page you used)

If the context does not contain what is needed to answer the question, reply with exactly:
NOT FOUND"""


# ---------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------


@lru_cache(maxsize=None)
def _pdf(doc: str):
    import pymupdf

    return pymupdf.open(common.PDF_DIR / doc)


@lru_cache(maxsize=4096)
def page_text(doc: str, page: int) -> str:
    """The page's PyMuPDF text layer (the same extraction method A indexes)."""
    return _pdf(doc)[page - 1].get_text().strip()


@lru_cache(maxsize=None)
def summaries() -> dict[str, str]:
    path = common.INDEX_DIR / "detect_summarize" / "summaries.jsonl"
    return {common.crop_key(r["crop"]): r["summary"] for r in map(json.loads, open(path))}


def image_block(path: Path) -> dict:
    data = base64.standard_b64encode(Path(path).read_bytes()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}}


def text_block(s: str) -> dict:
    return {"type": "text", "text": s}


def page_text_xml(doc: str, page: int) -> str:
    t = page_text(doc, page)
    return f"<page_text>\n{t if t else '(this page has no text layer)'}\n</page_text>"


def context_items(method: str, q: dict, ret_row: dict | None, top: int) -> list[dict]:
    """[{doc, page, kind, crop?}] in the order the reader sees them."""
    if method == "ORACLE":
        # run 4 added evidence pages to 10 questions. ORACLE keeps the pages it was answered
        # with in run 3, so reruns hit the cache instead of making new calls.
        frozen = ROOT / "results" / "answers" / "oracle_context_run3.json"
        if frozen.exists():
            pages = json.load(open(frozen))["pages"].get(q["id"])
            if pages:
                return [{"doc": d, "page": int(p), "kind": "image+text"} for d, p in pages]
        g = gold(q)
        own = [(d, p) for e in q.get("evidence_pages") or [] for d, p in
               [((e["doc"], int(e["page"])) if isinstance(e, dict) else (q["doc"], int(e)))]]
        ordered = list(dict.fromkeys(own + sorted(g)))  # brief order: evidence_pages order
        return [{"doc": d, "page": p, "kind": "image+text"} for d, p in ordered]
    items = []
    for h in ret_row["hits"][:top]:
        it = {"doc": h["doc"], "page": int(h["page"])}
        if method == "A":
            it["kind"] = "text"
        elif method == "B":
            if h.get("via") == "summary":
                it.update(kind="crop+summary", crop=h["crop"])
            else:
                it["kind"] = "text"
        elif method in ("C1", "C2", "D"):
            it["kind"] = "image"
        elif method == "E":
            it["kind"] = "image+text"
        items.append(it)
    return items


def build_content(items: list[dict], question: str) -> list[dict]:
    content = [text_block("Context:")]
    for i, it in enumerate(items, 1):
        head = f"[Item {i}] {it['doc']}, page {it['page']}"
        k = it["kind"]
        if k == "text":
            content.append(text_block(f"{head}: text of the page\n{page_text_xml(it['doc'], it['page'])}"))
        elif k == "image":
            content += [text_block(f"{head}: image of the page"), image_block(common.page_image_path(it["doc"], it["page"]))]
        elif k == "image+text":
            content += [text_block(f"{head}: image of the page, then its text layer"),
                        image_block(common.page_image_path(it["doc"], it["page"])),
                        text_block(page_text_xml(it["doc"], it["page"]))]
        elif k == "crop+summary":
            content += [text_block(f"{head}: image of a table or figure on this page, then a description of it"),
                        image_block(common.ROOT / it["crop"]),
                        text_block(f"<description>\n{summaries()[common.crop_key(it['crop'])]}\n</description>")]
        else:
            raise ValueError(k)
    content.append(text_block(f"Question: {question}"))
    return content


def build_request(items: list[dict], question: str) -> dict:
    return {"model": llm.READER_MODEL, "max_tokens": MAX_TOKENS, "system": SYSTEM,
            "output_config": {"effort": EFFORT},
            "messages": [{"role": "user", "content": build_content(items, question)}]}


def parse_reply(text: str) -> dict:
    t = (text or "").strip()
    if t.upper().startswith("NOT FOUND"):
        return {"answer": "NOT FOUND", "source": "", "not_found": True}
    ans, src = t, ""
    lines = t.splitlines()
    a_idx = next((i for i, l in enumerate(lines) if l.strip().lower().startswith("answer:")), None)
    s_idx = next((i for i, l in enumerate(lines) if l.strip().lower().startswith("source:")), None)
    if a_idx is not None:
        end = s_idx if (s_idx is not None and s_idx > a_idx) else len(lines)
        ans = "\n".join(lines[a_idx:end]).strip()[len("answer:"):].strip()
    if s_idx is not None:
        src = "\n".join(lines[s_idx:]).strip()[len("source:"):].strip()
    return {"answer": ans, "source": src, "not_found": ans.upper().startswith("NOT FOUND")}


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------


def load_ret_rows() -> dict[str, dict[str, dict]]:
    res_dir = SETTINGS["company"][0]
    out = {}
    for m in ["A", "B", "C1", "C2", "D", "E"]:
        f = res_dir / f"{RET_METHODS[m][0]}.jsonl"
        out[m] = {r["id"]: r for r in map(json.loads, open(f))}
    return out


def jobs(top: int, methods=ANSWER_METHODS, qids=None) -> list[dict]:
    qs = common.load_questions()
    ret = load_ret_rows()
    out = []
    for m in methods:
        for q in qs:
            if qids and q["id"] not in qids:
                continue
            row = ret[m][q["id"]] if m != "ORACLE" else None
            items = context_items(m, q, row, top)
            out.append({"method": m, "q": q, "items": items})
    return out


# ---------------------------------------------------------------------------
# Token estimate (dry run)
# ---------------------------------------------------------------------------


def image_tokens(path: Path) -> int:
    """Visual tokens after the API's resize (high-res tier: 2576 px long edge, 4784 tokens)."""
    w, h = Image.open(path).size
    rw, rh = resized_size(w, h, 2576, 4784)
    return math.ceil(rw / 28) * math.ceil(rh / 28)


def resized_size(width, height, max_edge, max_tokens):
    """Copied from the Claude API docs (vision-coordinates): the size the API resizes to."""
    def fits(w, h):
        return (math.ceil(w / 28) * 28 <= max_edge and math.ceil(h / 28) * 28 <= max_edge
                and math.ceil(w / 28) * math.ceil(h / 28) <= max_tokens)
    if fits(width, height):
        return width, height
    if height > width:
        h, w = resized_size(height, width, max_edge, max_tokens)
        return w, h
    aspect = width / height
    lo, hi = 1, width
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / aspect), 1)):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / aspect), 1)


def count_text_tokens(text: str) -> int:
    r = llm.client().messages.count_tokens(model=llm.READER_MODEL, messages=[{"role": "user", "content": text}])
    return r.input_tokens


def dry_run(top_options=(5, 3)):
    """Input tokens: images by the documented resize formula, text by count_tokens on
    every distinct text (free). Then check the estimate against count_tokens on a few
    whole requests. Output tokens come from the pilot (if run), else an assumption."""
    base = count_text_tokens(SYSTEM + "\n\nContext:\n\nQuestion: " + "x" * 200)
    est = {}
    text_cache: dict[str, int] = {}

    def ttok(s: str) -> int:
        if s not in text_cache:
            text_cache[s] = max(count_text_tokens(s) - 7, 0)  # minus the bare message overhead
        return text_cache[s]

    ttok("x")  # measure the overhead once (7 tokens for a one-word message)
    for top in top_options:
        tot = {m: 0 for m in ANSWER_METHODS}
        for j in jobs(top):
            n = base + ttok(j["q"]["question"])
            for it in j["items"]:
                n += 15  # item label
                if it["kind"] in ("text", "image+text"):
                    n += ttok(page_text_xml(it["doc"], it["page"]))
                if it["kind"] in ("image", "image+text"):
                    n += image_tokens(common.page_image_path(it["doc"], it["page"]))
                if it["kind"] == "crop+summary":
                    n += image_tokens(common.ROOT / it["crop"]) + ttok(summaries()[common.crop_key(it["crop"])])
            tot[j["method"]] += n
        est[top] = tot
        print(f"top {top}: input tokens by method:", {m: f"{v:,}" for m, v in tot.items()}, f"total {sum(tot.values()):,}")
    # check: whole requests through count_tokens
    check = []
    rng = random.Random(3)
    for j in rng.sample(jobs(5), 8):
        req = build_request(j["items"], j["q"]["question"])
        exact = llm.client().messages.count_tokens(model=req["model"], system=req["system"], messages=req["messages"]).input_tokens
        mine = base + ttok(j["q"]["question"]) + sum(
            15 + (ttok(page_text_xml(i["doc"], i["page"])) if i["kind"] in ("text", "image+text") else 0)
            + (image_tokens(common.page_image_path(i["doc"], i["page"])) if i["kind"] in ("image", "image+text") else 0)
            + ((image_tokens(common.ROOT / i["crop"]) + ttok(summaries()[common.crop_key(i["crop"])])) if i["kind"] == "crop+summary" else 0)
            for i in j["items"])
        check.append((j["method"], j["q"]["id"], mine, exact))
    print("estimate vs count_tokens on 8 whole requests:", [(m, q, a, b, f"{a / b - 1:+.1%}") for m, q, a, b in check])
    ratio = sum(c[3] for c in check) / sum(c[2] for c in check)  # exact / estimated
    return est, ratio, check


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------


def est_call_usd(req: dict, out_tokens: int = 1500) -> float:
    n_img = sum(1 for b in req["messages"][0]["content"] if b["type"] == "image")
    n_chars = sum(len(b.get("text", "")) for b in req["messages"][0]["content"]) + len(req["system"])
    return llm.usd(req["model"], n_img * 4784 + n_chars // 3, out_tokens)


def run(top: int, methods=ANSWER_METHODS, qids=None, workers=WORKERS, cap=BUDGET_USD - JUDGE_RESERVE_USD,
        offline: bool = False):
    """Answer every job. offline=True only collects what is already cached (no API calls).
    A credit-balance / auth error or the budget cap stops new calls; finished ones are kept."""
    import threading

    js = jobs(top, methods, qids)
    spent_before = llm.cache_spend()
    budget = llm.Budget(cap, spent=spent_before)
    print(f"{len(js)} reader calls (top {top}); ${spent_before:.2f} already spent on cached calls; cap ${cap:.2f}"
          + (" [offline: cache only]" if offline else ""), flush=True)
    results, stop, stop_reason = {}, threading.Event(), []

    def one(j):
        req = build_request(j["items"], j["q"]["question"])
        if offline or stop.is_set():
            return j, llm.cached("reader", req)
        try:
            return j, llm.call("reader", req, budget, est_call_usd(req))
        except llm.BudgetExceeded as e:
            stop.set(); stop_reason.append(str(e))
        except Exception as e:  # noqa: BLE001 - stop on account-level errors, re-raise the rest
            msg = str(getattr(e, "message", e))
            if "credit balance" in msg or getattr(e, "status_code", None) in (401, 403):
                stop.set(); stop_reason.append(msg[:200])
            else:
                raise
        return j, llm.cached("reader", req)

    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(one, j) for j in js]
        for f in as_completed(futs):
            j, rec = f.result()
            if rec is not None:
                results[(j["method"], j["q"]["id"])] = (j, rec)
            done += 1
            if done % 20 == 0 or done == len(js):
                print(f"{done}/{len(js)} processed, {len(results)} answered, ${budget.spent:.2f} spent in total, "
                      f"{time.time() - t0:.0f}s", flush=True)
    if stop_reason:
        print(f"STOPPED EARLY: {stop_reason[0]}", flush=True)
    write_results(results, top, expected={m: sum(1 for j in js if j["method"] == m) for m in methods})
    return results


def write_results(results: dict, top: int, expected: dict | None = None):
    OUT.mkdir(parents=True, exist_ok=True)
    by_m: dict[str, list] = {}
    for (m, qid), (j, rec) in results.items():
        q = j["q"]
        g = gold(q)
        ctx_pages = [(it["doc"], it["page"]) for it in j["items"]]
        by_m.setdefault(m, []).append({
            "id": qid, "method": m, "type": q["type"], "question": q["question"], "gold_answer": q["answer"],
            "top": top if m != "ORACLE" else None,
            "context": [{"doc": it["doc"], "page": it["page"], "kind": it["kind"], **({"crop": it["crop"]} if "crop" in it else {})}
                        for it in j["items"]],
            "context_has_gold": any(p in g for p in ctx_pages),
            "reply": rec["text"], **parse_reply(rec["text"]),
            "stop_reason": rec["stop_reason"], "input_tokens": rec["input_tokens"],
            "output_tokens": rec["output_tokens"], "usd": rec["usd"], "seconds": rec.get("seconds"),
            "model": rec.get("model"),
        })
    order = {q["id"]: i for i, q in enumerate(common.load_questions())}
    for m, rows in by_m.items():
        rows.sort(key=lambda r: order[r["id"]])
        with open(OUT / f"reader_{m}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"wrote {OUT.relative_to(ROOT)}/reader_{m}.jsonl ({len(rows)} rows)")
    if expected:  # which methods are complete
        status = {m: {"answered": len(by_m.get(m, [])), "expected": n, "complete": len(by_m.get(m, [])) == n}
                  for m, n in expected.items()}
        json.dump({"top": top, "methods": status}, open(OUT / "reader_status.json", "w"), indent=2)


PILOT_QIDS = ["fb_00799", "fb_01148", "chart_07"]  # one table (computed ratio), one text, one chart question


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--collect", action="store_true", help="write results from the cache only (no API calls)")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--methods", default=",".join(ANSWER_METHODS))
    ap.add_argument("--workers", type=int, default=WORKERS)
    args = ap.parse_args()
    if args.dry_run:
        dry_run()
    if args.pilot:
        res = run(args.top, qids=set(PILOT_QIDS), workers=args.workers)
        for (m, qid), (j, rec) in sorted(res.items()):
            print(m, qid, rec["stop_reason"], rec["input_tokens"], rec["output_tokens"], f"${rec['usd']:.4f}",
                  repr(rec["text"][:120]))
    if args.run or args.collect:
        run(args.top, methods=args.methods.split(","), workers=args.workers, offline=args.collect)
    if not (args.dry_run or args.pilot or args.run or args.collect):
        sys.exit(ap.print_help())
