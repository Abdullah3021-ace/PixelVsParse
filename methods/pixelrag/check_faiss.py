"""Cross-check: in-process numpy search (C1) vs upstream's FAISS index, same query vectors.

faiss and torch must not share a process on macOS (duplicate libomp), so this runs twice:
    .venv/bin/python -m methods.pixelrag.check_faiss encode   # torch: encode the 60 questions
    .venv/bin/python -m methods.pixelrag.check_faiss search   # faiss only: search index.faiss, compare
"""

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
C1 = ROOT / "indexes/pixelrag/c1"
QEMB = ROOT / "indexes/pixelrag/c1_query_emb.npy"


def encode():
    from methods import common

    qs = common.load_questions()
    np.save(QEMB, common.encode_queries([q["question"] for q in qs]))


def search():
    import faiss  # noqa: no torch in this process

    qs = json.load(open(ROOT / "data/questions.json"))
    qv = np.load(QEMB).astype(np.float32)
    index = faiss.read_index(str(C1 / "index.faiss"))
    meta = np.load(C1 / "metadata.npz")
    arts = json.load(open(C1 / "articles.json"))
    names = [Path(a["url"]).name for a in arts]
    print(f"faiss {faiss.__version__}: {type(index).__name__}, ntotal={index.ntotal}, "
          f"nlist={getattr(index, 'nlist', None)}, nprobe={getattr(index, 'nprobe', None)}")
    _, I = index.search(qv, 5)
    ours = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "results/retrieval/C1_pixelrag.jsonl")}
    same_top1 = same_top5 = 0
    for q, row in zip(qs, I):
        f_pages = [(names[meta["article_ids"][i]], int(meta["tile_indices"][i]) + 1) for i in row]
        o_pages = [(h["doc"], h["page"]) for h in ours[q["id"]]["hits"]]
        same_top1 += f_pages[0] == o_pages[0]
        same_top5 += f_pages == o_pages
    print(f"numpy vs FAISS: same top-1 on {same_top1}/{len(qs)}, identical top-5 list on {same_top5}/{len(qs)}")
    stats_p = ROOT / "indexes/build_stats.json"
    stats = json.load(open(stats_p))
    stats.setdefault("C1_pixelrag", {})["faiss_crosscheck"] = {
        "index": type(index).__name__, "nlist": getattr(index, "nlist", None), "nprobe": getattr(index, "nprobe", None),
        "same_top1": same_top1, "same_top5_list": same_top5, "n": len(qs)}
    json.dump(stats, open(stats_p, "w"), indent=2)


if __name__ == "__main__":
    {"encode": encode, "search": search}[sys.argv[1]]()
