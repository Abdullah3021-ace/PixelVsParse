"""Build C2: PixelRAG pages + queries embedded with the paper's LoRA adapter.

    .venv/bin/python -m methods.pixelrag.build_c2 merge   # merge adapter, save model
    .venv/bin/python -m methods.pixelrag.build_c2 embed   # embed C1's page renders with it

Why not `pixelrag index build` / `pixelrag serve --peft-adapter`?
- The build has no adapter option.
- serve's --peft-adapter wraps the outer Qwen3VLForConditionalGeneration with
  PeftModel, but this adapter's keys are relative to the inner Qwen3VLModel
  (base_model.model.language_model..., base_model.model.visual...). peft then logs
  "Found missing adapter keys" and the merge leaves every weight unchanged (we
  measured max |merged - base| = 0.0), i.e. a silent no-op.

What we do instead (no site-packages patching):
1. merge: load the base model in fp32, apply the adapter to the INNER model
   (model.model) with peft, merge_and_unload, save the merged weights in fp16 plus
   the processor to indexes/pixelrag/c2_merged_model/.
2. embed: run upstream `python -m pixelrag_embed.embed_cpu` unchanged, pointed at the
   C1 page renders and --model indexes/pixelrag/c2_merged_model. So the page side is
   upstream code with adapted weights, and the query side (methods.common.encode_queries)
   loads the same merged weights.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time

from methods import common
from methods.pixelrag.pixelrag_c import (ADAPTER_REPO, ADAPTER_SUBDIR, C1_DIR, C2_DIR,
                                         C2_MODEL_DIR)


def merge():
    import torch
    from huggingface_hub import snapshot_download
    from peft import PeftModel
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

    t0 = time.time()
    snap = snapshot_download(ADAPTER_REPO, allow_patterns=[f"{ADAPTER_SUBDIR}/*"])
    adapter = f"{snap}/{ADAPTER_SUBDIR}"
    model = Qwen3VLForConditionalGeneration.from_pretrained(common.EMBED_MODEL, dtype=torch.float32)
    ref = model.model.language_model.layers[0].self_attn.q_proj.weight.detach().clone()
    ref_v = model.model.visual.blocks[0].attn.qkv.weight.detach().clone()
    peft_inner = PeftModel.from_pretrained(model.model, adapter)
    model.model = peft_inner.merge_and_unload()
    d_llm = float((model.model.language_model.layers[0].self_attn.q_proj.weight - ref).abs().max())
    d_vit = float((model.model.visual.blocks[0].attn.qkv.weight - ref_v).abs().max())
    assert d_llm > 0 and d_vit > 0, "adapter did not change the weights"
    print(f"adapter merged: max|delta| LLM q_proj[0]={d_llm:.3g}, ViT qkv[0]={d_vit:.3g}")
    model = model.to(torch.float16)
    C2_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(C2_MODEL_DIR)
    AutoProcessor.from_pretrained(common.EMBED_MODEL).save_pretrained(C2_MODEL_DIR)
    secs = time.time() - t0
    common.write_build_stats("C2_pixelrag_lora", merge_seconds=round(secs, 1),
                             adapter=f"{ADAPTER_REPO}/{ADAPTER_SUBDIR}",
                             adapter_snapshot=snap.rsplit("/", 1)[-1],
                             merge_check={"llm_q_proj_max_delta": d_llm, "vit_qkv_max_delta": d_vit})
    print(f"saved merged model to {C2_MODEL_DIR} in {secs:.0f}s")


def embed():
    out = C2_DIR / "embeddings"
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(C1_DIR / "articles.json", C2_DIR / "articles.json")
    cmd = [sys.executable, "-m", "pixelrag_embed.embed_cpu",
           "--shard-dir", str(C1_DIR / "tiles"), "--output-dir", str(out),
           "--model", str(C2_MODEL_DIR), "--device", "auto"]
    print(" ".join(cmd))
    t0 = time.time()
    subprocess.run(cmd, check=True)
    secs = time.time() - t0
    common.write_build_stats("C2_pixelrag_lora", embed_seconds=round(secs, 1),
                             device=common.get_device(), index_dir=str(C2_DIR.relative_to(common.ROOT)))
    print(f"embedded in {secs:.0f}s")


if __name__ == "__main__":
    {"merge": merge, "embed": embed}[sys.argv[1]]()
