"""Method D: ColQwen2.5 (late interaction over page images), optional.

Runs in the separate .venv-colpali environment (colpali-engine):
    .venv-colpali/bin/python -m methods.colpali.colqwen build [--no-cap]
    .venv-colpali/bin/python -m eval.score_retrieval --method D

- Model: vidore/colqwen2.5-v0.2 (LoRA on vidore/colqwen2.5-base, Qwen2.5-VL-3B), bf16 on MPS,
  default processor settings (max 768 visual tokens per page).
- Pages: the same 200-dpi renders the C1 PixelRAG build wrote (methods.common.page_image_path).
- Index: one multi-vector embedding (n_tokens x 128) per page, saved as fp16.
- Search: MaxSim late-interaction scores (processor.score_multi_vector), top-k pages.
- Time cap: after the first pages and after every part, the build projects the total
  time and stops (writing indexes/colpali/status.json) if it would take more than ~90
  minutes. Finished parts are kept; rerunning resumes. --no-cap disables that check;
  --max-total-min N is a hard limit that always applies (stop if the projected or actual
  total embedding time, earlier runs included, exceeds N minutes).
  Run 2: stopped at 128/1456 pages (projected 97-126 min on this M5); see REPORT_STEP2.md.
  Run 2b: resumed with --no-cap --max-total-min 150 (the brief's 2.5 h limit).
"""

from __future__ import annotations

import json
import sys
import time
from functools import lru_cache

from methods import common

MODEL = "vidore/colqwen2.5-v0.2"
OUT = common.INDEX_DIR / "colpali"
PARTS = OUT / "parts"
BATCH = 2
PART_SIZE = 64
TIME_CAP_MIN = 90
PROBE_PAGES = 24


def all_pages() -> list[tuple[str, int]]:
    import pymupdf

    out = []
    for doc in common.DOCS:
        with pymupdf.open(common.PDF_DIR / doc) as d:
            out += [(doc, i + 1) for i in range(len(d))]
    return out


@lru_cache(maxsize=1)
def load_model():
    import torch
    from colpali_engine.models import ColQwen2_5, ColQwen2_5_Processor

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    dtype = torch.bfloat16 if device != "cpu" else torch.float32
    # load on CPU, then move: with device_map="mps" transformers 5.27.1 materialises the
    # LoRA weights on MPS from worker threads and segfaults (exit 139) on this machine
    model = ColQwen2_5.from_pretrained(MODEL, torch_dtype=dtype, device_map="cpu").to(device).eval()
    processor = ColQwen2_5_Processor.from_pretrained(MODEL)
    return model, processor, device


def build(no_cap: bool = False, max_total_min: float | None = None):
    import torch
    from PIL import Image

    OUT.mkdir(parents=True, exist_ok=True)
    PARTS.mkdir(parents=True, exist_ok=True)
    pages = all_pages()
    json.dump(pages, open(OUT / "pages.json", "w"))
    t_load = time.time()
    model, processor, device = load_model()
    t_load = time.time() - t_load

    stats_path = OUT / "build_progress.json"
    prog = json.load(open(stats_path)) if stats_path.exists() else {"embed_seconds": 0.0, "done_parts": []}
    n_parts = (len(pages) + PART_SIZE - 1) // PART_SIZE
    t_start = time.time()
    pages_this_run = 0
    for pi in range(n_parts):
        if pi in prog["done_parts"]:
            continue
        chunk = pages[pi * PART_SIZE:(pi + 1) * PART_SIZE]
        embs = []
        for s in range(0, len(chunk), BATCH):
            imgs = [Image.open(common.page_image_path(d, p)) for d, p in chunk[s:s + BATCH]]
            batch = processor.process_images(imgs).to(device)
            with torch.no_grad():
                e = model(**batch)
            mask = batch["attention_mask"].bool()
            embs += [e[i][mask[i]].to(torch.float16).cpu() for i in range(len(imgs))]
            del batch, e, mask
            if device == "mps":
                torch.mps.empty_cache()  # without this, per-page time grew from 3.0 to 5.5 s over 128 pages
            pages_this_run += len(imgs)
            if pages_this_run == PROBE_PAGES:
                rate = (time.time() - t_start) / pages_this_run
                remaining = sum(1 for j in range(n_parts) if j not in prog["done_parts"]) * PART_SIZE
                proj_min = (prog["embed_seconds"] + rate * remaining) / 60
                print(f"probe: {rate:.2f} s/page -> projected total {proj_min:.0f} min", flush=True)
                if max_total_min and proj_min > max_total_min:
                    json.dump({"stopped": True, "reason": f"projected {proj_min:.0f} min > hard limit {max_total_min:.0f} min",
                               "s_per_page": rate}, open(OUT / "status.json", "w"), indent=2)
                    print("stopping: over the hard limit")
                    return
                if proj_min > TIME_CAP_MIN and not no_cap:
                    json.dump({"stopped": True, "reason": f"projected {proj_min:.0f} min > {TIME_CAP_MIN} min",
                               "s_per_page": rate}, open(OUT / "status.json", "w"), indent=2)
                    print("stopping: over the time cap")
                    return
        torch.save(embs, PARTS / f"part_{pi:03d}.pt")
        prog["done_parts"].append(pi)
        prog["embed_seconds"] += time.time() - t_start
        t_start = time.time()
        json.dump(prog, open(stats_path, "w"))
        remaining = sum(1 for j in range(n_parts) if j not in prog["done_parts"]) * PART_SIZE
        rate = prog["last_part_s_per_page"] = (prog["embed_seconds"] - prog.get("_prev", 0.0)) / len(chunk)
        prog["_prev"] = prog["embed_seconds"]
        proj_min = (prog["embed_seconds"] + rate * remaining) / 60
        json.dump(prog, open(stats_path, "w"))
        print(f"part {pi + 1}/{n_parts} done ({prog['embed_seconds'] / 60:.1f} min so far, "
              f"{rate:.2f} s/page, projected total {proj_min:.0f} min)", flush=True)
        if max_total_min and (proj_min > max_total_min or prog["embed_seconds"] / 60 > max_total_min):
            json.dump({"stopped": True, "reason": f"projected {proj_min:.0f} min > hard limit {max_total_min:.0f} min",
                       "s_per_page": rate, "parts_done": len(prog["done_parts"]), "n_parts": n_parts},
                      open(OUT / "status.json", "w"), indent=2)
            print("stopping: over the hard limit")
            return
        if proj_min > TIME_CAP_MIN * 1.1 and not no_cap:
            json.dump({"stopped": True, "reason": f"projected {proj_min:.0f} min > ~{TIME_CAP_MIN} min",
                       "s_per_page": rate, "parts_done": len(prog["done_parts"]), "n_parts": n_parts},
                      open(OUT / "status.json", "w"), indent=2)
            print("stopping: over the time cap")
            return

    all_embs = []
    for pi in range(n_parts):
        all_embs += torch.load(PARTS / f"part_{pi:03d}.pt")
    assert len(all_embs) == len(pages)
    torch.save(all_embs, OUT / "page_embeddings.pt")
    n_vec = sum(e.shape[0] for e in all_embs)
    common.write_build_stats(
        "D_colqwen", model=MODEL, device=device, pages=len(pages), vectors=n_vec,
        vectors_per_page=round(n_vec / len(pages), 1), dim=int(all_embs[0].shape[1]),
        model_load_seconds=round(t_load, 1), build_seconds=round(prog["embed_seconds"], 1),
        index_dir=str(OUT.relative_to(common.ROOT)),
    )
    json.dump({"stopped": False}, open(OUT / "status.json", "w"))
    print(f"done: {len(pages)} pages, {n_vec} vectors, {prog['embed_seconds'] / 60:.1f} min")


@lru_cache(maxsize=1)
def load_index():
    import torch

    pages = [tuple(x) for x in json.load(open(OUT / "pages.json"))]
    embs = torch.load(OUT / "page_embeddings.pt")
    return pages, embs


def retrieve(question: str, k: int = 5, docs=None) -> list[dict]:
    """docs: if given, only pages of these PDFs are scored (filter before ranking)."""
    import torch

    model, processor, device = load_model()
    pages, embs = load_index()
    allowed = None if docs is None else set(docs)
    sel = [i for i, (d, _) in enumerate(pages) if allowed is None or d in allowed]
    batch = processor.process_queries([question]).to(device)
    with torch.no_grad():
        q = model(**batch)
    q = [q[0][batch["attention_mask"][0].bool()].to(torch.float16)]
    scores = processor.score_multi_vector(q, [embs[i] for i in sel], device=device)[0].float()
    top = torch.topk(scores, min(k, len(sel)))
    return [{"doc": pages[sel[i]][0], "page": int(pages[sel[i]][1]), "score": float(s),
             "image": str(common.page_image_path(*pages[sel[i]]).relative_to(common.ROOT))}
            for s, i in zip(top.values.tolist(), top.indices.tolist())]


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        mt = sys.argv[sys.argv.index("--max-total-min") + 1] if "--max-total-min" in sys.argv else None
        build(no_cap="--no-cap" in sys.argv, max_total_min=float(mt) if mt else None)
    else:
        print(retrieve(" ".join(sys.argv[1:]) or "AES recourse debt maturities"))
