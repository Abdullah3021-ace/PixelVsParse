# Upstream issues found so far

These are bugs and gaps in projects we depend on, found while building pixel_vs_parse (REPORT_SETUP.md, REPORT_STEP2.md, REPORT_STEP2B.md). **Nothing has been filed.** Each entry gives what happens, a minimal repro, and a suggested fix.

Versions unless stated: pixelrag 0.4.0, torch 2.16.0, transformers 5.27.1, peft 0.22.0, faiss-cpu 1.16.1, Python 3.12.14, macOS 27.0 on an Apple M5. Paths below are relative to `site-packages/`.

| # | Project | Issue | Severity | Found |
|---|---|---|---|---|
| 1 | PixelRAG | README example: a single-file `source.path` indexes 0 documents, then the build crashes in FAISS | breaks the quick start | setup |
| 2 | PixelRAG | README installs `[index,pdf]`, but `pixelrag serve` needs the `[serve]` extra | breaks the quick start | setup |
| 3 | PixelRAG | `serve` looks for `articles.json` and `tiles/` in the current folder, not in `--index-dir` | breaks the quick start | setup |
| 4 | PixelRAG (+ faiss-cpu / torch wheels) | macOS: faiss and torch load two OpenMP runtimes, so serve segfaults at model load, then aborts on the first search | serve unusable on macOS without an unsafe flag | setup |
| 5 | PixelRAG | `serve --peft-adapter` silently does nothing with the published adapter | wrong results, silently | step 2 |
| 6 | PixelRAG | `pixelrag index build` has no adapter option; the CPU/MPS embedder cannot apply one at all | paper setup can't be reproduced off-GPU | step 2 |
| 7 | PixelRAG | Request-id log filter is on the root logger, so every log line raises `KeyError: 'req'` | log noise that hides real errors | setup |
| 8 | PixelRAG | `serve --device` offers only `cpu` / `cuda`, while the index build runs on `mps` | slower queries on Apple silicon | setup |
| 9 | PixelRAG | `embed_cpu` computes LM-head logits for every token, then throws them away | wasted memory and compute | step 2 |
| 10 | FinanceBench | README field names don't match the data files; the GitHub repo has no LICENSE file | confusing docs | setup |
| 11 | transformers / colpali-engine | Loading ColQwen2.5 with `device_map="mps"` (as colpali-engine's README suggests) segfaults | crash on Apple silicon | step 2 |

---

## 1. PixelRAG: single-file `source.path` indexes nothing, then FAISS crashes

**What happens.** The README's "index a PDF and search it locally" config points `source.path` at one file (`./paper.pdf`). The build logs `Rendering 0 documents`, then fails in the FAISS stage with `No shard files found!` (exit 1). The error says nothing about the source path.

**Cause.** `pixelrag_index/sources/local.py`, `LocalSource.__init__`, does `sorted(self.path.rglob("*"))`. On a file path, `rglob` yields nothing.

**Minimal repro.**
```bash
mkdir t && cd t && curl -L -o paper.pdf https://raw.githubusercontent.com/StarTrail-org/PixelRAG/main/assets/pixelrag-paper.pdf
cat > pixelrag.yaml <<'EOF'
source:
  type: local
  path: ./paper.pdf
embed:
  model: Qwen/Qwen3-VL-Embedding-2B
  device: auto
output: ./paper_index
EOF
pixelrag index build      # "Rendering 0 documents" ... "No shard files found!"
```

**Suggested fix.** In `LocalSource`, accept a file: `files = [self.path] if self.path.is_file() else sorted(self.path.rglob("*"))`. Also make the build stop right after rendering with a clear message when 0 documents were found (e.g. "source.path matched no supported files"), instead of failing two stages later in FAISS.

## 2. PixelRAG: README install line lacks the serve dependencies

**What happens.** The README installs `pixelrag[index,pdf]` and then runs `pixelrag serve`. Serve cannot start, because fastapi and uvicorn come only with the `serve` (or `all`) extra (see the `Provides-Extra` entries in the package metadata).

**Minimal repro.**
```bash
uv venv --python 3.12 && uv pip install 'pixelrag[index,pdf]'
python -c "import fastapi"                    # ModuleNotFoundError: neither [index] nor [pdf] installs it
```

**Suggested fix.** Change the README to `pixelrag[index,pdf,serve]`. Optionally, have `pixelrag serve` catch the ImportError and print the install command.

## 3. PixelRAG: `serve` doesn't find `articles.json` / `tiles/` inside `--index-dir`

**What happens.** `pixelrag serve --index-dir ./paper_index` (the README command) fails with `FileNotFoundError: './articles.json'`. The index build writes `articles.json` and `tiles/` inside its output folder. But serve's `--articles-json` and `--tiles-dir` default to `./articles.json` and `./tiles` in the current directory (`pixelrag_serve/api.py`, `main()`).

**Minimal repro.** After the build in #1 (with `path: ./docs`), run `pixelrag serve --index-dir ./paper_index`.

**Suggested fix.** When `--articles-json` / `--tiles-dir` (and their env vars) are not given, default them to `<index-dir>/articles.json` and `<index-dir>/tiles`. Fall back to the current directory only if those don't exist.

## 4. PixelRAG on macOS: faiss + torch load two OpenMP runtimes

**What happens.** `pixelrag_serve/api.py` does `import faiss` at module top, before torch and transformers are imported. The faiss-cpu and torch macOS wheels each bundle their own `libomp.dylib`.
- **At model load:** the process segfaults while transformers loads weights from worker threads.
- **If the import order is fixed:** the first search aborts with `OMP: Error #15: Initializing libomp.dylib, but found libomp.dylib already initialized`.
- **Only workaround found:** `KMP_DUPLICATE_LIB_OK=TRUE`, which Intel documents as unsafe.

**Minimal repro (crash 1).**
```bash
python -c "import faiss, torch; from transformers import Qwen3VLForConditionalGeneration as M; M.from_pretrained('Qwen/Qwen3-VL-Embedding-2B')"
# segfault; the same line with torch imported before faiss, or with OMP_NUM_THREADS=1, loads fine
```
For crash 2, run `pixelrag serve` with torch imported first (we used a wrapper script) and send one `/search` request.

**Suggested fix.**
- **Segfault:** import faiss lazily inside `main()` after the model is loaded, or import torch first.
- **Error #15:** document the macOS caveat. Better, offer an exact numpy search path for small indexes so the server process does not need faiss at all. For ~1.5k vectors, numpy gave identical top-1 pages to FAISS on all 60 of our questions and identical scores on the smoke test.
- **Longer term:** ask faiss-cpu to link against a shared OpenMP runtime on macOS.

## 5. PixelRAG: `serve --peft-adapter` is a silent no-op with the published adapter

**What happens.** `pixelrag serve --peft-adapter <dir>` (`pixelrag_serve/api.py`, around line 700) does:
```python
model = Qwen3VLForConditionalGeneration.from_pretrained(...)
model = PeftModel.from_pretrained(model, adapter_path)
model = model.merge_and_unload()
```
The published adapter `Chrisyichuan/wiki-screenshot-embedding-lora` (checkpoint `lora_vit/ckpt200`, the one the PixelRAG README links) was trained on the inner `Qwen3VLModel`, so its keys are `base_model.model.language_model.*` and `base_model.model.visual.*`.
- **No adapter weights load.** On the outer `Qwen3VLForConditionalGeneration` those modules live under `model.*`. peft only logs a warning (`Found missing adapter keys ...`).
- **No weights change.** `merge_and_unload()` merges freshly initialised LoRA weights whose B matrices are zero. We measured max |Δ| = 0.0 over all weights.
- **No error.** Serve then answers queries with the base model and does not report it.

**Upstream already knows this key mismatch.** `pixelrag_embed/embed.py` (the CUDA embedder, `--adapter`, direct_gpu backend) remaps the keys with `re.sub(r"^(base_model\.model\.)(language_model\.|visual\.)", r"\1model.\2", k)` and loads them with `set_peft_model_state_dict`. Its comment explains why. The serve path never got the same fix.

**Minimal repro.**
```python
import torch
from huggingface_hub import snapshot_download
from peft import PeftModel
from transformers import Qwen3VLForConditionalGeneration as M
a = snapshot_download("Chrisyichuan/wiki-screenshot-embedding-lora", allow_patterns="lora_vit/ckpt200/*") + "/lora_vit/ckpt200"
base = M.from_pretrained("Qwen/Qwen3-VL-Embedding-2B", dtype=torch.float32)
w = base.model.language_model.layers[0].self_attn.q_proj.weight.detach().clone()
merged = PeftModel.from_pretrained(base, a).merge_and_unload()    # what serve does; warns "Found missing adapter keys"
print((merged.model.language_model.layers[0].self_attn.q_proj.weight - w).abs().max())   # 0.0: nothing merged
# applying it to the inner model instead, PeftModel.from_pretrained(base.model, a).merge_and_unload(),
# changes the LLM and ViT weights (max |delta| ~1e-4 over the model)
```

**Suggested fix.** Apply the adapter to `model.model` (the inner `Qwen3VLModel`), or reuse the key remap from `embed.py`. Then assert after merging that some weights changed, and fail loudly if none did. The same check would catch this in any path that loads an adapter.

## 6. PixelRAG: no adapter option in `pixelrag index build` (and none in the CPU/MPS embedder)

**What happens.** To reproduce the paper's setup, the adapter must be applied to both the page side and the query side. But:
- `pixelrag index build` (`pixelrag_index/pipelines.py`, stage 3) never passes an adapter to the embedder.
- On `device: cpu | mps | auto` it runs `pixelrag_embed.embed_cpu`, which has no adapter argument at all.
- Only the CUDA embedder `pixelrag_embed.embed --adapter` supports one, with the direct_gpu backend.

So on a Mac, or from the documented build command, the LoRA index cannot be built, and serve's flag (#5) would apply the adapter to queries only even if it worked.

**Minimal repro.** Check `pixelrag index build --help` and the config schema: there is no adapter field. `python -m pixelrag_embed.embed_cpu --help` has no `--adapter`.

**Suggested fix.** Add `embed.adapter` to the build config and pass it through to both embedders. Give `embed_cpu` the same `--adapter` handling as `embed.py`, including the key remap. Our workaround was to merge the adapter into a saved full checkpoint and pass that as `--model`.

## 7. PixelRAG: request-id log filter raises `KeyError: 'req'` on every log line

**What happens.** `pixelrag_serve/api.py` registers `_RequestIDFilter` with `logging.getLogger().addFilter(...)` and sets the format to `... [%(req)s] %(message)s`. Filters on a logger only run for records logged directly on that logger, not for records that propagate up from child loggers (`search_api`, `uvicorn`, ...). So those records reach the root handler without a `req` attribute. Every line prints `--- Logging error --- ... KeyError: 'req'` instead of the message, which hid the real errors behind #3 and #4.

**Minimal repro.**
```python
import logging
class F(logging.Filter):
    def filter(self, r): r.req = "-"; return True
logging.getLogger().addFilter(F())
logging.basicConfig(format="[%(req)s] %(message)s")
logging.getLogger("child").warning("hi")      # --- Logging error --- KeyError: 'req'
```

**Suggested fix.** After `basicConfig`, attach the filter to the root handlers (`for h in logging.getLogger().handlers: h.addFilter(...)`). Alternatively, use a formatter with a default, `logging.Formatter(fmt, defaults={"req": "-"})` (Python ≥ 3.10).

## 8. PixelRAG: `serve --device` has no `mps`

**What happens.** `pixelrag index build` embeds on Apple MPS (`device: auto`), but `pixelrag serve` accepts only `--device cpu|cuda`. On a Mac, queries are encoded on the CPU in fp32: 6.8 s for the first query, 0.58 s after that in our smoke test. In-process MPS encoding took about 0.1 s per query.

**Suggested fix.** Add `mps` (and `auto`) to the choices, with the same dtype logic as `embed_cpu` (fp16 on MPS). We checked that query vectors encoded in fp16 on MPS match fp32 on CPU to cosine ≥ 0.99999, with identical top-1 pages on 60/60 questions.

## 9. PixelRAG: `embed_cpu` computes the LM-head logits it doesn't use

**What happens.** `pixelrag_embed/embed_cpu.py` (around line 199) runs `outputs = model(**inputs, output_hidden_states=True)` on `Qwen3VLForConditionalGeneration` and keeps only `outputs.hidden_states[-1]`. The full forward also applies the LM head to every token: vocab 151,936 × hidden 2,048, about 311M parameters.
- **Memory:** a `[n_tokens, 151936]` logits tensor per input, roughly 0.3 GB in fp16 for a ~1,000-token 10-K page.
- **Compute:** a matmul whose output is thrown away.

When we reused this pattern to embed 8 × 400-token text chunks per batch, the process grew to 14 GB and swapped 9.6 GB on a 16 GB machine.

**Minimal repro.**
```python
o1 = model(**inputs, output_hidden_states=True).hidden_states[-1]
o2 = model.model(**inputs).last_hidden_state      # skips the LM head
assert (o1 - o2).abs().max() == 0                  # bit-identical in transformers 5.27.1
```

**Suggested fix.** Use `model.model(**inputs).last_hidden_state`, which `pixelrag_serve.api._encode_queries` already does on the query side. The embeddings stay bit-identical.

## 10. FinanceBench: README field names don't match the data; no LICENSE file

**What happens.**
- **Field names:** the README of `patronus-ai/financebench` describes the field `evidence_doc_name` and the field `comany_sector_gics` (with a typo). In `data/financebench_open_source.jsonl` the evidence items use `doc_name`, and `data/financebench_document_information.jsonl` uses `gics_sector`.
- **License:** the GitHub repo has no LICENSE file. The Hugging Face dataset card (`PatronusAI/financebench`) declares `cc-by-nc-4.0`.

**Minimal repro.** `head -1 data/financebench_open_source.jsonl | python -m json.tool` and compare with the README's field list.

**Suggested fix.** Update the README field names, add a LICENSE file matching the dataset card, and add a note that `evidence_page_num` is 0-indexed. We verified 0-indexing on 52/52 evidence items; the README does say so, but it is easy to miss.

## 11. transformers / colpali-engine: `device_map="mps"` segfaults while loading ColQwen2.5

**What happens.** `ColQwen2_5.from_pretrained("vidore/colqwen2.5-v0.2", torch_dtype=torch.bfloat16, device_map="mps")` exits with code 139 (segfault). colpali-engine 0.3.18's README suggests this call (`device_map="cuda:0",  # or "mps" if on Apple Silicon`). The crash is in transformers 5.27.1's threaded weight loading (`core_model_loading`) while it materialises the LoRA weights on MPS. Loading on CPU and then calling `.to("mps")` works, and is what we use.

**Minimal repro.** (colpali-engine 0.3.18, torch 2.13.0, transformers 5.27.1, peft 0.20.0, Apple M5)
```python
import torch
from colpali_engine.models import ColQwen2_5
m = ColQwen2_5.from_pretrained("vidore/colqwen2.5-v0.2", torch_dtype=torch.bfloat16, device_map="mps")   # exit 139
m = ColQwen2_5.from_pretrained("vidore/colqwen2.5-v0.2", torch_dtype=torch.bfloat16, device_map="cpu").to("mps")  # works
```

**Suggested fix.**
- **transformers:** load sequentially (no worker threads) when the target device is MPS, or expose an option to disable threaded loading.
- **colpali-engine:** until that is fixed, change the README comment to load on CPU and then call `.to("mps")`.

We have not checked whether this reproduces with other models or with peft 0.22.0. A clean repro on another machine would be worth having before filing.

---

## Not bugs, but worth raising

- **PixelRAG embeds pages at ~100 dpi.** `embed_cpu._clamp_width` shrinks every page to at most 875 px wide before the processor sees it, so a US Letter 10-K page is embedded at about 868×1120. The width is a hard-coded constant (`_MAX_CHUNK_WIDTH`). A config option would make it possible to test denser renders for small-print financial tables.
- **PixelRAG `article_id` is a position in the sorted file list**, so adding or removing a PDF renumbers every document. Hits carry `url`, which is stable. A short note in the docs saying to key results on `url` would help.
- **FAISS settings on small corpora:** with nlist = 36 and the default nprobe = 128, search is exhaustive (fine). The build still prints the k-means warning "please provide at least 39 training points" for tiny corpora such as the 35-page smoke test, which looks like an error but isn't.
