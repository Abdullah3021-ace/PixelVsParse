macOS: `pixelrag serve` crashes because faiss and torch each load their own OpenMP

On macOS, `pixelrag serve` crashes, and the only workaround I found is an environment flag documented as unsafe.

**What happens**

`pixelrag_serve/api.py` imports `faiss` at module top, before torch and transformers. The faiss-cpu and torch macOS wheels each bundle their own `libomp.dylib`.

1. **Segfault at model load:** the process segfaults while transformers loads the model weights from worker threads.
2. **Abort on the first search:** with torch imported first (to get past 1), the first `/search` aborts with `OMP: Error #15: Initializing libomp.dylib, but found libomp.dylib already initialized`.

`KMP_DUPLICATE_LIB_OK=TRUE` makes both go away, but Intel documents it as unsafe.

**Minimal repro (crash 1)**

```bash
python -c "import faiss, torch; from transformers import Qwen3VLForConditionalGeneration as M; M.from_pretrained('Qwen/Qwen3-VL-Embedding-2B')"
# segfault. The same line with torch imported before faiss, or with OMP_NUM_THREADS=1, loads fine.
```

For crash 2, run `pixelrag serve` with torch imported before faiss (e.g. a small wrapper script), then send one `/search` request.

**Environment**

pixelrag 0.4.0, faiss-cpu 1.16.1, torch 2.16.0, transformers 5.27.1, Python 3.12.14, macOS 27.0 (Apple M5).

**Suggested fix**

- **For the segfault:** import faiss lazily inside `main()` after the model is loaded, or import torch first.
- **For Error #15:** document the macOS caveat. Better, offer an exact numpy search path for small indexes, so the server process doesn't need faiss at all. For an index of ~1.5k page vectors, numpy search gave the same top-1 pages as FAISS on all 60 of our test questions.
- **Longer term:** the real fix is for the faiss-cpu macOS wheel to use a shared OpenMP runtime; it may be worth a note to faiss-wheels.
