"""Shared code for every retrieval method.

Interface every method exposes:

    retrieve(question: str, k: int = 5, docs=None) -> list[dict]
        each dict: {"doc": <pdf file name>, "page": <1-indexed page>, "score": float, ...extras}
        docs: optional collection of PDF file names. When given, everything outside
        those PDFs is removed BEFORE ranking (the "company filter" setting, run 2b).
        Same indexes, nothing rebuilt.

Rules (see REPORT_STEP2.md):
- All methods index the same 13 PDFs in data/pdfs/.
- Text methods (A, B) embed with the same model PixelRAG uses
  (Qwen/Qwen3-VL-Embedding-2B), with the same query-side encoding as upstream
  pixelrag_serve.api._encode_queries (system instruction + user text,
  last-token pooling of last_hidden_state, L2 normalise).
- Everything is cached under indexes/ (gitignored).
- Never import faiss in a process that also imports torch (duplicate libomp on
  macOS -> segfault / OMP Error #15). Search is plain numpy.
"""

from __future__ import annotations

import json
import os
import re
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "data" / "pdfs"
INDEX_DIR = ROOT / "indexes"
QUESTIONS = ROOT / "data" / "questions.json"


def crop_key(crop: str) -> str:
    """A method-B crop's path below its crops/ folder (e.g. "AES_2022_10K/p0202_0_table.jpg").
    Crops are matched on this key, so stored paths stay valid if the index folder is renamed."""
    return str(crop).replace("\\", "/").split("/crops/", 1)[-1]

DOCS = sorted(p.name for p in PDF_DIR.glob("*.pdf"))

EMBED_MODEL = "Qwen/Qwen3-VL-Embedding-2B"
# == pixelrag_serve.api.DEFAULT_INSTRUCTION (copied, not imported: that module imports faiss)
QUERY_INSTRUCTION = "Retrieve images or text relevant to the user's query."

# Shared page renders: the 200-dpi JPEGs PixelRAG's own renderer wrote for C1.
C1_DIR = INDEX_DIR / "pixelrag" / "c1"


# ---------------------------------------------------------------------------
# Questions / corpus helpers
# ---------------------------------------------------------------------------


def load_questions() -> list[dict]:
    return json.load(open(QUESTIONS))


def company_of(doc: str) -> str:
    """Company key from a FinanceBench-style file name: 'AES_2022Q4_PRESENTATION.pdf' -> 'AES',
    'JOHNSON_JOHNSON_2022_10K.pdf' -> 'JOHNSON_JOHNSON'."""
    m = re.match(r"(.+?)_20\d\d", doc)
    assert m, doc
    return m.group(1)


def company_docs(doc: str) -> list[str]:
    """All corpus PDFs of the same company as `doc` (company-filter setting).
    For a chart question this is the deck + that company's 10-K; for a FinanceBench
    question on AES, J&J or Verizon it is the 10-K + that company's deck."""
    c = company_of(doc)
    return [d for d in DOCS if company_of(d) == c]


@lru_cache(maxsize=1)
def c1_article_ids() -> dict[str, int]:
    """doc file name -> PixelRAG article_id (= tile directory number)."""
    arts = json.load(open(C1_DIR / "articles.json"))
    return {Path(a["url"]).name: i for i, a in enumerate(arts)}


def page_image_path(doc: str, page: int) -> Path:
    """200-dpi JPEG render of (doc, 1-indexed page) from the C1 PixelRAG build."""
    aid = c1_article_ids()[doc]
    return C1_DIR / "tiles" / f"{aid}.png.tiles" / f"tile_{page - 1:04d}.jpg"


def dir_size_bytes(path: Path) -> int:
    path = Path(path)
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def top_pages(chunk_scores: np.ndarray, chunk_docs: list[str], chunk_pages: np.ndarray,
              k: int, extras: list[dict] | None = None, docs=None) -> list[dict]:
    """Max-pool chunk scores to pages, return the top-k distinct pages.

    A page's score is its best chunk; extras of that best chunk are attached.
    docs: if given, only chunks from these PDFs are ranked (filter before ranking).
    """
    if docs is not None:
        allowed = set(docs)
        assert allowed <= set(DOCS), allowed - set(DOCS)
        idx = np.array([i for i, d in enumerate(chunk_docs) if d in allowed], dtype=int)
        order = idx[np.argsort(-chunk_scores[idx])]
    else:
        order = np.argsort(-chunk_scores)
    seen, out = set(), []
    for i in order:
        key = (chunk_docs[i], int(chunk_pages[i]))
        if key in seen:
            continue
        seen.add(key)
        hit = {"doc": key[0], "page": key[1], "score": float(chunk_scores[i])}
        if extras is not None and extras[i]:
            hit.update(extras[i])
        out.append(hit)
        if len(out) == k:
            break
    return out


# ---------------------------------------------------------------------------
# Qwen3-VL-Embedding (the model PixelRAG uses), in process
# ---------------------------------------------------------------------------


def get_device() -> str:
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    if torch.cuda.is_available():
        return "cuda"
    return "cpu"


_QWEN: dict = {}


def load_qwen(model: str = EMBED_MODEL, device: str | None = None):
    """Load a Qwen3-VL-Embedding checkpoint like pixelrag_embed.embed_cpu does
    (fp16 on MPS/CUDA, fp32 on CPU, SDPA attention). `model` is a HF id or a local
    directory (C2 uses a LoRA-merged copy saved under indexes/). Cached per (model, device)."""
    import torch
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

    device = device or get_device()
    key = (str(model), device)
    if key in _QWEN:
        return _QWEN[key]
    dtype = torch.float32 if device == "cpu" else torch.float16
    processor = AutoProcessor.from_pretrained(str(model), trust_remote_code=True)
    processor.tokenizer.padding_side = "right"  # last-token pooling below assumes right padding
    m = Qwen3VLForConditionalGeneration.from_pretrained(
        str(model), trust_remote_code=True, dtype=dtype, attn_implementation="sdpa"
    )
    m = m.to(device).eval()
    _QWEN[key] = (m, processor, device)
    return _QWEN[key]


def _pool_last(last_hidden, attention_mask):
    import torch

    idx = attention_mask.sum(dim=1) - 1
    pooled = last_hidden[torch.arange(last_hidden.size(0), device=last_hidden.device), idx]
    return torch.nn.functional.normalize(pooled.float(), p=2, dim=-1)


def encode_queries(texts: list[str], batch_size: int = 8, **load_kw) -> np.ndarray:
    """Query side, identical to pixelrag_serve.api._encode_queries (text-only queries):
    system = QUERY_INSTRUCTION, user = question; model.model(...).last_hidden_state;
    last-token pooling; L2 normalise."""
    import torch

    model, processor, device = load_qwen(**load_kw)
    out = []
    for s in range(0, len(texts), batch_size):
        msgs = [
            [
                {"role": "system", "content": [{"type": "text", "text": QUERY_INSTRUCTION}]},
                {"role": "user", "content": [{"type": "text", "text": q}]},
            ]
            for q in texts[s: s + batch_size]
        ]
        prompts = [processor.apply_chat_template(m, tokenize=False, add_generation_prompt=True) for m in msgs]
        inputs = processor(text=prompts, return_tensors="pt", padding=True)
        inputs = {k: v.to(device) if hasattr(v, "to") else v for k, v in inputs.items()}
        with torch.no_grad():
            o = model.model(**inputs)
        out.append(_pool_last(o.last_hidden_state, inputs["attention_mask"]).cpu().numpy())
    return np.concatenate(out).astype(np.float32)


def encode_doc_texts(texts: list[str], batch_size: int = 8, log_every: int = 200, **load_kw) -> np.ndarray:
    """Document side for TEXT chunks, mirroring PixelRAG's document side
    (pixelrag_embed.embed_cpu): no system prompt / no instruction, a single user
    turn, add_generation_prompt=True, final hidden state, last-token pooling,
    L2 normalise. The only change vs PixelRAG is that the user turn holds the
    chunk text instead of [page image, "What is shown in this image?"]."""
    import torch

    model, processor, device = load_qwen(**load_kw)
    # sort by length so batches pad little; restore order at the end
    order = np.argsort([len(t) for t in texts])
    embs = np.zeros((len(texts), model.config.text_config.hidden_size), dtype=np.float32)
    t0 = time.time()
    for bi, s in enumerate(range(0, len(texts), batch_size)):
        ids = order[s: s + batch_size]
        msgs = [[{"role": "user", "content": [{"type": "text", "text": texts[i]}]}] for i in ids]
        prompts = [processor.apply_chat_template(m, tokenize=False, add_generation_prompt=True) for m in msgs]
        inputs = processor(text=prompts, return_tensors="pt", padding=True)
        inputs = {k: v.to(device) if hasattr(v, "to") else v for k, v in inputs.items()}
        with torch.no_grad():
            # == model(**inputs, output_hidden_states=True).hidden_states[-1] as embed_cpu uses
            # (verified bit-identical in transformers 5.27.1), without computing LM-head logits
            # for every token (~1 GB per batch of 8x400 tokens; that thrashed 16 GB of RAM).
            o = model.model(**inputs)
        embs[ids] = _pool_last(o.last_hidden_state, inputs["attention_mask"]).cpu().numpy()
        del o, inputs
        if device == "mps" and bi % 20 == 0:
            torch.mps.empty_cache()
        done = min(s + batch_size, len(texts))
        if log_every and (done // batch_size) % max(1, log_every // batch_size) == 0:
            rate = done / (time.time() - t0)
            print(f"  embedded {done}/{len(texts)} ({rate:.1f}/s)", flush=True)
    return embs


def free_qwen():
    import gc

    import torch

    _QWEN.clear()
    gc.collect()
    if torch.backends.mps.is_available():
        torch.mps.empty_cache()


# ---------------------------------------------------------------------------
# Build-stats bookkeeping (read by eval/score_retrieval.py)
# ---------------------------------------------------------------------------


def write_build_stats(method: str, **stats):
    """Merge stats into indexes/build_stats.json; a value of None deletes that key
    (so a rerun can clear a note that no longer applies)."""
    path = INDEX_DIR / "build_stats.json"
    allstats = json.load(open(path)) if path.exists() else {}
    entry = allstats.setdefault(method, {})
    for key, val in stats.items():
        if val is None:
            entry.pop(key, None)
        else:
            entry[key] = val
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(allstats, open(path, "w"), indent=2)


def read_build_stats() -> dict:
    path = INDEX_DIR / "build_stats.json"
    return json.load(open(path)) if path.exists() else {}


os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
