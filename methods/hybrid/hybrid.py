"""Method E (run 3): hybrid of B and C2 by Reciprocal Rank Fusion.

    score(page) = sum over {B, C2} of 1 / (RRF_K + rank), rank = 1-based position of the
    page in that method's ranking, using the top DEPTH pages of each; a page missing from
    one list gets nothing from it.

RRF_K = 60 and DEPTH = 20 as specified; no tuning. Ties (equal fused score) are broken by
the page's best single rank, then by its rank in B (B first), fixed before any scoring.

No new index. Two ways to get E's ranking, which give the same result:
- fuse(): from rankings already computed by B and C2 (eval/score_retrieval.py stores each
  method's top-20 ranking, so E needs no models; this is what the eval uses);
- retrieve(): live, calling B's and C2's retrieve() with k=DEPTH (loads both embedding
  models: the base Qwen3-VL-Embedding-2B for B and the merged LoRA model for C2).
"""

from __future__ import annotations

RRF_K = 60
DEPTH = 20


def fuse(rank_b: list[dict], rank_c2: list[dict], k: int = 5) -> list[dict]:
    """RRF of two page rankings (lists of {"doc", "page", ...}, best first) -> top-k pages."""
    pages: dict[tuple[str, int], dict] = {}
    for name, ranking in (("B", rank_b[:DEPTH]), ("C2", rank_c2[:DEPTH])):
        for r, h in enumerate(ranking, 1):
            key = (h["doc"], int(h["page"]))
            e = pages.setdefault(key, {"doc": key[0], "page": key[1], "score": 0.0, "ranks": {}})
            assert name not in e["ranks"], f"duplicate page in {name}'s ranking: {key}"
            e["ranks"][name] = r
            e["score"] += 1.0 / (RRF_K + r)
    inf = 10**9
    order = sorted(pages.values(), key=lambda e: (-e["score"], min(e["ranks"].values()), e["ranks"].get("B", inf)))
    return [dict(e, score=round(e["score"], 6)) for e in order[:k]]


def retrieve(question: str, k: int = 5, docs=None) -> list[dict]:
    from methods.detect_summarize import detect_summarize
    from methods.pixelrag import pixelrag_c

    rank_b = detect_summarize.retrieve(question, k=DEPTH, docs=docs)
    rank_c2 = pixelrag_c.retrieve_c2(question, k=DEPTH, docs=docs)
    return fuse(rank_b, rank_c2, k=k)
