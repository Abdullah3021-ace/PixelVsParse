"""Shared Claude API plumbing for run 3 (reader and judge): key loading, a disk cache
keyed by the full request, a thread-safe budget guard, and prices.

The API key comes from the environment or the project-root .env (git-ignored). It is
read into this process only and never printed or logged.

Every call is cached under indexes/llm_cache/<kind>/<sha256 of the request>.json, so a
rerun with the same inputs costs nothing. Only successful, usable responses are cached
(stop_reason end_turn / refusal / max_tokens); errors and schema failures are not.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "indexes" / "llm_cache"

READER_MODEL = "claude-sonnet-5-6"
JUDGE_MODEL = "claude-sonnet-5-6"
# $ per million tokens (claude-sonnet-5-6; prompts here are far below any long-context tier)
PRICES = {"claude-sonnet-5-6": (2.00, 10.00)}


def usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES[model]
    return input_tokens / 1e6 * pin + output_tokens / 1e6 * pout


def load_api_key() -> None:
    """Put ANTHROPIC_API_KEY into this process's environment from .env if it is not set."""
    env_file = ROOT / ".env"
    if not os.environ.get("ANTHROPIC_API_KEY") and env_file.exists():
        for line in env_file.read_text().splitlines():
            k, _, v = line.strip().removeprefix("export ").partition("=")
            if k.strip() == "ANTHROPIC_API_KEY" and v.strip():
                os.environ["ANTHROPIC_API_KEY"] = v.strip().strip("'\"")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set (environment or .env)")


_client = None


def client():
    global _client
    if _client is None:
        import anthropic

        load_api_key()
        _client = anthropic.Anthropic(max_retries=6, timeout=600)
    return _client


def request_key(req: dict) -> str:
    return hashlib.sha256(json.dumps(req, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def cache_path(kind: str, req: dict) -> Path:
    return CACHE / kind / f"{request_key(req)}.json"


def cached(kind: str, req: dict) -> dict | None:
    p = cache_path(kind, req)
    return json.load(open(p)) if p.exists() else None


class Budget:
    """Thread-safe spend guard: reserve an estimate before a call, settle with the actual cost."""

    def __init__(self, cap_usd: float, spent: float = 0.0):
        self.cap = cap_usd
        self.spent = spent
        self.reserved = 0.0
        self.lock = threading.Lock()

    def reserve(self, est: float) -> bool:
        with self.lock:
            if self.spent + self.reserved + est > self.cap:
                return False
            self.reserved += est
            return True

    def settle(self, est: float, actual: float):
        with self.lock:
            self.reserved -= est
            self.spent += actual


def call(kind: str, req: dict, budget: Budget | None = None, est_usd: float = 0.0) -> dict:
    """messages.create(**req) with a disk cache. Returns a plain record:
    {text, stop_reason, input_tokens, output_tokens, usd, model, id, seconds, cached}."""
    hit = cached(kind, req)
    if hit is not None:
        return dict(hit, cached=True)
    if budget is not None and not budget.reserve(est_usd):
        raise BudgetExceeded(f"budget cap ${budget.cap:.2f} reached (spent ${budget.spent:.2f})")
    t0 = time.time()
    actual = 0.0
    try:
        resp = client().messages.create(**req)
        u = resp.usage
        actual = usd(req["model"], u.input_tokens, u.output_tokens)
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        rec = {"text": text, "stop_reason": resp.stop_reason, "input_tokens": u.input_tokens,
               "output_tokens": u.output_tokens, "usd": round(actual, 6), "model": resp.model,
               "id": resp.id, "seconds": round(time.time() - t0, 2)}
        if resp.stop_reason == "refusal" and getattr(resp, "stop_details", None):
            rec["refusal_category"] = getattr(resp.stop_details, "category", None)
        if resp.stop_reason != "schema_enforcement_failed":
            p = cache_path(kind, req)
            p.parent.mkdir(parents=True, exist_ok=True)
            json.dump(rec, open(p, "w"), ensure_ascii=False, indent=1)
        return dict(rec, cached=False)
    finally:
        if budget is not None:
            budget.settle(est_usd, actual)


class BudgetExceeded(RuntimeError):
    pass


def cache_spend(kind: str | None = None) -> float:
    """Total $ of every cached call (all kinds, or one)."""
    dirs = [CACHE / kind] if kind else [d for d in CACHE.glob("*") if d.is_dir()]
    return sum(json.load(open(f))["usd"] for d in dirs for f in d.glob("*.json"))
