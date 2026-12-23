"""Method C: PixelRAG, retrieved in process with numpy.

C1 (main): the index written by `pixelrag index build -c methods/pixelrag/pixelrag_c1.yaml`
           (base Qwen/Qwen3-VL-Embedding-2B, as shipped).
C2 (bonus): same page renders, embedded by upstream pixelrag_embed.embed_cpu with the
           paper's LoRA adapter (Chrisyichuan/wiki-screenshot-embedding-lora, lora_vit/ckpt200)
           merged into the weights; queries encoded with the same merged weights.
           Built by methods/pixelrag/build_c2.py.

We read the upstream outputs directly (embeddings/shard_000.npz + articles.json) and
do exact cosine search in numpy. We never import faiss or pixelrag_serve here
(faiss + torch in one process crashes on macOS; see REPORT_STEP2.md).
Mapping: doc = basename(url), page = tile_index + 1.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from methods import common

C1_DIR = common.INDEX_DIR / "pixelrag" / "c1"
C2_DIR = common.INDEX_DIR / "pixelrag" / "c2"
C2_MODEL_DIR = common.INDEX_DIR / "pixelrag" / "c2_merged_model"
ADAPTER_REPO = "Chrisyichuan/wiki-screenshot-embedding-lora"
ADAPTER_SUBDIR = "lora_vit/ckpt200"

VARIANTS = {
    "c1": {"dir": C1_DIR, "model": common.EMBED_MODEL},
    "c2": {"dir": C2_DIR, "model": str(C2_MODEL_DIR)},
}


@lru_cache(maxsize=4)
def load_index(variant: str):
    d = VARIANTS[variant]["dir"]
    z = np.load(d / "embeddings" / "shard_000.npz")
    arts = json.load(open(C1_DIR / "articles.json"))  # C2 reuses C1's renders and article ids
    names = [Path(a["url"]).name for a in arts]
    embs = z["embeddings"].astype(np.float32)
    docs = [names[a] for a in z["article_ids"]]
    pages = z["tile_indices"].astype(int) + 1
    return embs, docs, pages


def retrieve(question: str, k: int = 5, variant: str = "c1", docs=None) -> list[dict]:
    embs, page_docs, pages = load_index(variant)
    q = common.encode_queries([question], model=VARIANTS[variant]["model"])[0]
    scores = embs @ q
    extras = [{"image": str(common.page_image_path(d, int(p)).relative_to(common.ROOT))} for d, p in zip(page_docs, pages)]
    return common.top_pages(scores, page_docs, pages, k, extras, docs=docs)


def retrieve_c1(question: str, k: int = 5, docs=None) -> list[dict]:
    return retrieve(question, k, "c1", docs=docs)


def retrieve_c2(question: str, k: int = 5, docs=None) -> list[dict]:
    return retrieve(question, k, "c2", docs=docs)
