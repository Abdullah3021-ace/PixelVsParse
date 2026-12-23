"""Method A: plain text RAG.

Build:   .venv/bin/python -m methods.text_rag.text_rag build
Query:   from methods.text_rag import retrieve; retrieve("question", k=5)

- Text per page with PyMuPDF (page.get_text()).
- Chunks of ~400 tokens with ~50 overlap (stride 350), counted with the
  embedding model's own tokenizer; a chunk never crosses a page; every chunk
  keeps doc + page.
- Embeddings: Qwen/Qwen3-VL-Embedding-2B, text input (methods.common).
- Search: cosine similarity (dot product of L2-normalised vectors) in numpy.
  A page's score = its best chunk; return the top-k distinct pages.
"""

from __future__ import annotations

import json
import re
import sys
import time
from functools import lru_cache

import numpy as np

from methods import common

OUT = common.INDEX_DIR / "text_rag"
CHUNK_TOKENS = 400
OVERLAP = 50


def page_texts() -> list[tuple[str, int, str]]:
    import pymupdf

    out = []
    for doc in common.DOCS:
        with pymupdf.open(common.PDF_DIR / doc) as d:
            for i, p in enumerate(d):
                t = p.get_text()
                t = re.sub(r"[ \t]+", " ", t)
                t = re.sub(r"\n\s*\n+", "\n", t).strip()
                out.append((doc, i + 1, t))
    return out


def make_chunks() -> list[dict]:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(common.EMBED_MODEL)
    stride = CHUNK_TOKENS - OVERLAP
    chunks = []
    for doc, page, text in page_texts():
        if not text:
            continue
        enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
        offs = enc["offset_mapping"]
        n = len(offs)
        start = 0
        while True:
            end = min(start + CHUNK_TOKENS, n)
            chunks.append({
                "chunk_id": len(chunks), "doc": doc, "page": page,
                "tok_start": start, "tok_end": end, "n_tokens": end - start,
                "text": text[offs[start][0]: offs[end - 1][1]],
            })
            if end >= n:
                break
            start += stride
    return chunks


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    chunks = make_chunks()
    t_chunk = time.time() - t0
    with open(OUT / "chunks.jsonl", "w") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    n_pages_total = sum(1 for _ in page_texts())
    n_pages_with_text = len({(c["doc"], c["page"]) for c in chunks})
    print(f"{len(chunks)} chunks from {n_pages_with_text}/{n_pages_total} pages with text ({t_chunk:.1f}s)")

    t1 = time.time()
    common.load_qwen()
    t_load = time.time() - t1
    t2 = time.time()
    embs = common.encode_doc_texts([c["text"] for c in chunks])
    t_embed = time.time() - t2
    np.save(OUT / "embeddings.npy", embs.astype(np.float16))
    common.write_build_stats(
        "A_text_rag",
        chunks=len(chunks), pages_with_text=n_pages_with_text, pages_total=n_pages_total,
        chunk_seconds=round(t_chunk, 1), model_load_seconds=round(t_load, 1),
        embed_seconds=round(t_embed, 1), build_seconds=round(t_chunk + t_embed, 1),
        device=common.get_device(), index_dir=str(OUT.relative_to(common.ROOT)),
    )
    print(f"embedded in {t_embed:.1f}s")


@lru_cache(maxsize=1)
def load_index():
    chunks = [json.loads(l) for l in open(OUT / "chunks.jsonl")]
    embs = np.load(OUT / "embeddings.npy").astype(np.float32)
    docs = [c["doc"] for c in chunks]
    pages = np.array([c["page"] for c in chunks])
    return chunks, embs, docs, pages


def retrieve(question: str, k: int = 5, docs=None) -> list[dict]:
    chunks, embs, chunk_docs, pages = load_index()
    q = common.encode_queries([question])[0]
    scores = embs @ q
    extras = [{"chunk_id": c["chunk_id"]} for c in chunks]
    return common.top_pages(scores, chunk_docs, pages, k, extras, docs=docs)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build()
    elif len(sys.argv) > 1 and sys.argv[1] == "chunks":
        cs = make_chunks()
        print(len(cs), "chunks; token stats:", np.percentile([c["n_tokens"] for c in cs], [5, 50, 95]))
    else:
        print(retrieve(" ".join(sys.argv[1:]) or "What was AES's recourse debt?"))
