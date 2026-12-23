"""Method B: detect tables/figures -> summarise each crop -> search text + summaries.

Pipeline:
    .venv-layout/bin/python methods/detect_summarize/detect.py      # crops (DocLayout-YOLO)
    .venv/bin/python -m methods.detect_summarize.summarize          # needs ANTHROPIC_API_KEY
    .venv/bin/python -m methods.detect_summarize.detect_summarize build     # embed summaries
Query:
    from methods.detect_summarize import retrieve

Index = exactly Method A's text chunks + one text item per summarised crop, embedded
with the same model and the same document-side encoding. So B vs A isolates what
the summaries add. A page's score is its best item (chunk or summary); when the
best item is a summary, the hit also carries the crop path.

Run 2: no API key was available, so summaries.jsonl does not exist and B's index
is identical to A's (B's retrieval results equal A's).
"""

from __future__ import annotations

import json
import sys
import time
from functools import lru_cache

import numpy as np

from methods import common
from methods.text_rag import text_rag

OUT = common.INDEX_DIR / "detect_summarize"
SUMMARIES = OUT / "summaries.jsonl"
SUMMARY_EMB = OUT / "summary_embeddings.npy"


def summary_items() -> list[dict]:
    if not SUMMARIES.exists():
        return []
    rows = [json.loads(l) for l in open(SUMMARIES)]
    return [r for r in rows if r.get("summary")]


def build():
    items = summary_items()
    if not items:
        print("no summaries on disk: B's index = A's text chunks only")
        common.write_build_stats("B_detect_summarize", summaries_indexed=0, summary_embed_seconds=0.0)
        return
    t0 = time.time()
    embs = common.encode_doc_texts([r["summary"] for r in items])
    np.save(SUMMARY_EMB, embs.astype(np.float16))
    common.write_build_stats("B_detect_summarize", summaries_indexed=len(items),
                             summary_embed_seconds=round(time.time() - t0, 1))


@lru_cache(maxsize=1)
def load_index():
    chunks, embs, docs, pages = text_rag.load_index()
    extras = [{"via": "text", "chunk_id": c["chunk_id"]} for c in chunks]
    items = summary_items()
    if items and SUMMARY_EMB.exists():
        s_embs = np.load(SUMMARY_EMB).astype(np.float32)
        assert len(s_embs) == len(items), "summary embeddings out of date: rerun build"
        embs = np.concatenate([embs, s_embs])
        docs = docs + [r["doc"] for r in items]
        pages = np.concatenate([pages, np.array([r["page"] for r in items])])
        crops = OUT.relative_to(common.ROOT) / "crops"
        extras = extras + [{"via": "summary", "crop": str(crops / common.crop_key(r["crop"])), "cls": r["cls"]}
                           for r in items]
    return embs, docs, pages, extras


def retrieve(question: str, k: int = 5, docs=None) -> list[dict]:
    embs, item_docs, pages, extras = load_index()
    q = common.encode_queries([question])[0]
    return common.top_pages(embs @ q, item_docs, pages, k, extras, docs=docs)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build()
    else:
        print(retrieve(" ".join(sys.argv[1:]) or "AES recourse debt maturities"))
