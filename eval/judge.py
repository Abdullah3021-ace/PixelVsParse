"""Run 3: LLM judge for the reader's answers.

    .venv/bin/python -m eval.judge            # judge every answer in results/answers/reader_<M>.jsonl
    .venv/bin/python -m eval.judge --collect  # same output from the cache only (no API calls)

Judge: claude-sonnet-5-6 (no `temperature`: the model rejects it; adaptive thinking at
effort "medium", the default), structured output {"reason", "label"}. It sees the
question, the gold answer and the reader's answer (the "Answer:" part; the "Source:" line
is dropped), never the method name or the context. Every call is cached.

Labels: CORRECT, PARTIAL, WRONG, NOT_FOUND -> results/answers/judged_<M>.jsonl
"""

from __future__ import annotations

import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from eval import llm
from eval.answers import ANSWER_METHODS, BUDGET_USD, OUT

LABELS = ["CORRECT", "PARTIAL", "WRONG", "NOT_FOUND"]
MAX_TOKENS = 8000
EFFORT = "medium"
WORKERS = 6

SYSTEM = """You grade answers to questions about companies' financial documents. You are given a question, the gold (reference) answer, and a candidate answer. Decide whether the candidate gives the same answer as the gold answer.

Labels:
- CORRECT: the candidate gives the gold answer's key facts, values or conclusion for everything the question asks.
- PARTIAL: the candidate gets part of what the question asks right, but another required part is missing or wrong (for example one of two requested values, or the right figure without the yes/no conclusion the question asks for).
- WRONG: the candidate gives an answer, and its key value or conclusion does not match the gold answer.
- NOT_FOUND: the candidate gives no answer, for example it says "NOT FOUND" or that the information is not available.

Treat these as equivalent to the gold answer:
- rounding to the precision stated in either answer (21.6% and 22%; $4,118 million and $4.1 billion);
- unit changes when the amounts agree ($ millions vs $ billions, thousands vs millions);
- sign conventions when the magnitude matches (an effective tax rate written as (0.6)% vs 0.62%; a loss written as -$5,022 vs $(5,022));
- different wording for the same facts.

The gold answer may contain explanation, working or extra figures that the question did not ask for: do not require those. Judge only what the question asks. If the candidate adds extra detail, ignore it unless it contradicts the gold answer. Compare with the gold answer only: do not use your own knowledge of the companies."""

SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "label": {"type": "string", "enum": LABELS},
    },
    "required": ["reason", "label"],
    "additionalProperties": False,
}


def build_request(question: str, gold: str, answer: str) -> dict:
    user = f"Question: {question}\n\nGold answer: {gold}\n\nCandidate answer: {answer}"
    return {"model": llm.JUDGE_MODEL, "max_tokens": MAX_TOKENS, "system": SYSTEM,
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
            "messages": [{"role": "user", "content": user}]}


def candidate_text(row: dict) -> str:
    """What the judge sees: the reader's answer without the Source line."""
    if row.get("not_found"):
        return "NOT FOUND"
    return row.get("answer") or row.get("reply") or ""


def judge_row(row: dict, budget: llm.Budget | None, offline: bool) -> dict | None:
    req = build_request(row["question"], row["gold_answer"], candidate_text(row))
    if offline:
        rec = llm.cached("judge", req)
    else:
        rec = None
        for _ in range(3):  # schema_enforcement_failed is not cached; resending can succeed
            rec = llm.call("judge", req, budget, est_usd=llm.usd(llm.JUDGE_MODEL, 1500, 1500))
            if rec["stop_reason"] != "schema_enforcement_failed":
                break
    if rec is None:
        return None
    try:
        out = json.loads(rec["text"])
        label, reason = out["label"], out["reason"]
        assert label in LABELS
    except Exception:  # noqa: BLE001
        label, reason = "UNPARSED", rec["text"][:300]
    return {"label": label, "judge_reason": reason, "judge_stop_reason": rec["stop_reason"],
            "judge_input_tokens": rec["input_tokens"], "judge_output_tokens": rec["output_tokens"],
            "judge_usd": rec["usd"]}


def run(offline: bool = False, workers: int = WORKERS):
    budget = llm.Budget(BUDGET_USD, spent=llm.cache_spend())
    stop, why = threading.Event(), []
    for m in ANSWER_METHODS:
        f = OUT / f"reader_{m}.jsonl"
        if not f.exists():
            continue
        rows = [json.loads(l) for l in open(f)]

        def one(r):
            if stop.is_set() and not offline:
                return r, judge_row(r, None, True)
            try:
                return r, judge_row(r, budget, offline)
            except llm.BudgetExceeded as e:
                stop.set(); why.append(str(e))
            except Exception as e:  # noqa: BLE001
                msg = str(getattr(e, "message", e))
                if "credit balance" in msg or getattr(e, "status_code", None) in (401, 403):
                    stop.set(); why.append(msg[:200])
                else:
                    raise
            return r, judge_row(r, None, True)

        judged = {}
        with ThreadPoolExecutor(workers) as ex:
            for fut in as_completed([ex.submit(one, r) for r in rows]):
                r, j = fut.result()
                if j is not None:
                    judged[r["id"]] = dict(r, **j)
        out = [judged[r["id"]] for r in rows if r["id"] in judged]
        with open(OUT / f"judged_{m}.jsonl", "w") as fh:
            for r in out:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{m}: judged {len(out)}/{len(rows)} answers, ${budget.spent:.2f} spent in total (reader + judge)", flush=True)
    if why:
        print(f"STOPPED EARLY: {why[0]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--collect", action="store_true")
    ap.add_argument("--workers", type=int, default=WORKERS)
    args = ap.parse_args()
    run(offline=args.collect, workers=args.workers)
