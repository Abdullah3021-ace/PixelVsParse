"""Method B, step 2: one text summary per detected table/figure crop, via a vision API.

    .venv/bin/python -m methods.detect_summarize.summarize --dry-run   # count crops, estimate cost, no API calls
    .venv/bin/python -m methods.detect_summarize.summarize             # needs ANTHROPIC_API_KEY

Needs ANTHROPIC_API_KEY in the environment, or in a project-root .env file
(gitignored; one line ANTHROPIC_API_KEY=...). Only the Anthropic path is implemented.

- Model: claude-haiku-5-5 (small, fast vision model), effort "low", thinking disabled
  (a transcription task; allowed on Haiku 5.5 at effort <= high), max_tokens 2048 so long
  10-K tables are not cut off (stop_reason is recorded per crop).
- Every summary is cached in indexes/detect_summarize/summaries.jsonl (one line per
  crop) and skipped on rerun.
- Tokens and cost are tracked per call (usage.input_tokens / usage.output_tokens).
  Hard budget cap: $10 total across reruns. Before each call we check that
  spent + a worst-case estimate for that call stays under the cap; otherwise we stop
  and report how far we got.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import time
from pathlib import Path

from PIL import Image

from methods import common

OUT = common.INDEX_DIR / "detect_summarize"
DETECTIONS = OUT / "detections.jsonl"
SUMMARIES = OUT / "summaries.jsonl"

MODEL = "claude-haiku-5-5"
USD_PER_MTOK_IN = 0.10   # prompts up to 100K tokens
USD_PER_MTOK_OUT = 0.50
BUDGET_USD = 10.0
MAX_TOKENS = 2048
MAX_EDGE = 1568          # downscale crops so the long edge is at most this many px

PROMPT = (
    "This image is a {kind} cropped from page {page} of the PDF '{doc}' (a company's financial "
    "filing or earnings presentation). Write a plain-text description that would let someone find "
    "this {kind} with a search query. Include: the title or topic; every row/column label, legend "
    "entry, category and axis label; all periods, dates and units; and the key numbers with what "
    "each number refers to (e.g. 'Q4 2022 Service & other revenue: $27.6B'). If it is a table, "
    "list its rows with their values. Do not add commentary or information that is not in the image."
)


def image_tokens_estimate(w: int, h: int) -> int:
    """Roughly one token per 28x28 patch after downscaling to MAX_EDGE."""
    s = min(1.0, MAX_EDGE / max(w, h))
    return int((w * s) * (h * s) / 784) + 1


def load_crop_png(path: Path) -> tuple[str, tuple[int, int]]:
    img = Image.open(path).convert("RGB")
    s = min(1.0, MAX_EDGE / max(img.size))
    if s < 1.0:
        img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.standard_b64encode(buf.getvalue()).decode("utf-8"), img.size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    dets = [json.loads(l) for l in open(DETECTIONS)]
    done = {}
    if SUMMARIES.exists():
        for l in open(SUMMARIES):
            r = json.loads(l)
            done[common.crop_key(r["crop"])] = r
    todo = [d for d in dets if common.crop_key(d["crop"]) not in done]
    spent = sum(r.get("usd", 0.0) for r in done.values())

    est_in = sum(image_tokens_estimate(d["bbox"][2] - d["bbox"][0], d["bbox"][3] - d["bbox"][1]) + 200 for d in todo)
    est_out = 350 * len(todo)
    est_usd = est_in / 1e6 * USD_PER_MTOK_IN + est_out / 1e6 * USD_PER_MTOK_OUT
    print(f"{len(dets)} crops, {len(done)} already summarised (${spent:.4f} spent), {len(todo)} to go; "
          f"estimate ~{est_in:,} input + ~{est_out:,} output tokens = ~${est_usd:.2f} on {MODEL}")
    if args.dry_run:
        return
    env_file = common.ROOT / ".env"
    if not os.environ.get("ANTHROPIC_API_KEY") and env_file.exists():
        for line in env_file.read_text().splitlines():
            k, _, v = line.strip().removeprefix("export ").partition("=")
            if k.strip() == "ANTHROPIC_API_KEY" and v.strip():
                os.environ["ANTHROPIC_API_KEY"] = v.strip().strip("'\"")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is not set: summaries skipped (run with --dry-run for an estimate).")

    import anthropic

    client = anthropic.Anthropic()
    t0 = time.time()
    n_ok = n_refused = n_err_run = 0
    with open(SUMMARIES, "a") as f:
        for i, d in enumerate(todo):
            crop = common.ROOT / d["crop"]
            b64, size = load_crop_png(crop)
            worst = (image_tokens_estimate(*size) + 300) / 1e6 * USD_PER_MTOK_IN + MAX_TOKENS / 1e6 * USD_PER_MTOK_OUT
            if spent + worst > BUDGET_USD:
                print(f"budget cap: stopping after {n_ok} new summaries (${spent:.2f} spent, "
                      f"{len(todo) - i} crops left)")
                break
            kind = "table" if d["cls"] == "table" else "chart or figure"
            try:
                resp = client.messages.create(
                    model=MODEL,
                    max_tokens=MAX_TOKENS,
                    output_config={"effort": "low"},
                    thinking={"type": "disabled"},
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                            {"type": "text", "text": PROMPT.format(kind=kind, page=d["page"], doc=d["doc"])},
                        ],
                    }],
                )
            except anthropic.RateLimitError:
                print("rate limited after retries; stopping (rerun to continue)")
                break
            except anthropic.APIStatusError as e:
                print(f"API error {e.status_code} on {d['crop']}: {e.message}; skipping")
                n_err_run += 1
                if n_err_run >= 5:
                    print("5 API errors in a row: stopping (rerun to continue)")
                    break
                continue
            except anthropic.APIConnectionError:
                print("connection error; stopping (rerun to continue)")
                break
            n_err_run = 0
            usd = resp.usage.input_tokens / 1e6 * USD_PER_MTOK_IN + resp.usage.output_tokens / 1e6 * USD_PER_MTOK_OUT
            spent += usd
            if resp.stop_reason == "refusal":
                n_refused += 1
                text = ""
            else:
                text = "".join(b.text for b in resp.content if b.type == "text").strip()
                n_ok += 1
            f.write(json.dumps({
                "crop": d["crop"], "doc": d["doc"], "page": d["page"], "cls": d["cls"],
                "summary": text, "model": MODEL, "stop_reason": resp.stop_reason,
                "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
                "usd": usd,
            }, ensure_ascii=False) + "\n")
            f.flush()
            if (i + 1) % 50 == 0:
                print(f"{i + 1}/{len(todo)} crops, ${spent:.3f} spent", flush=True)

    rows = [json.loads(l) for l in open(SUMMARIES)] if SUMMARIES.exists() else []
    prev = common.read_build_stats().get("B_detect_summarize", {})
    n_sum = sum(1 for r in rows if r["summary"])
    common.write_build_stats(
        "B_detect_summarize",
        summary_model=MODEL, detections=len(dets), summaries=n_sum, summaries_partial=n_sum < len(dets),
        summary_refusals=sum(1 for r in rows if r["stop_reason"] == "refusal"),
        summary_truncated=sum(1 for r in rows if r["stop_reason"] == "max_tokens"),
        summary_input_tokens=sum(r["input_tokens"] for r in rows),
        summary_output_tokens=sum(r["output_tokens"] for r in rows),
        api_usd=round(sum(r["usd"] for r in rows), 4),
        summary_seconds=round(prev.get("summary_seconds", 0.0) + time.time() - t0, 1),  # summed over reruns
        summary_note=None,  # clear the "no API key set" note from run 2
    )
    print(f"done: {len(rows)} summaries on disk, ${spent:.3f} total")


if __name__ == "__main__":
    main()
