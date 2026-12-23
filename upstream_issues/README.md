# Upstream issue drafts (not filed)

Ready-to-paste GitHub issue texts, written from [../UPSTREAM_ISSUES.md](../UPSTREAM_ISSUES.md). Nothing here has been filed. In each file, the first line is the issue title and the rest is the body.

| File | Repo | Title |
|---|---|---|
| `pixelrag_01_single_file_source.md` | StarTrail-org/PixelRAG | Single-file `source.path` indexes 0 documents, then the build fails in FAISS |
| `pixelrag_02_quickstart_serve.md` | StarTrail-org/PixelRAG | README quick start: `pixelrag serve` needs the `[serve]` extra and doesn't look inside `--index-dir` |
| `pixelrag_03_macos_openmp.md` | StarTrail-org/PixelRAG | macOS: `pixelrag serve` crashes because faiss and torch each load their own OpenMP |
| `pixelrag_04_peft_adapter_noop.md` | StarTrail-org/PixelRAG | `serve --peft-adapter` silently loads no weights from the published LoRA adapter |
| `pixelrag_05_adapter_in_index_build.md` | StarTrail-org/PixelRAG | No way to apply the LoRA adapter when building an index (and none on CPU/MPS) |
| `pixelrag_06_small_fixes.md` | StarTrail-org/PixelRAG | Three small fixes: log filter `KeyError: 'req'`, `serve --device mps`, unused LM-head logits in `embed_cpu` |
| `pixelrag_07_suggestions.md` | StarTrail-org/PixelRAG | Suggestions: configurable embedding width, stable document ids, quieter FAISS warning |
| `financebench_readme_note.md` | patronus-ai/financebench | README field names don't match the data files; add a LICENSE file |
| `colpali_mps_segfault.md` | illuin-tech/colpali (+ huggingface/transformers) | Loading ColQwen2.5 with `device_map="mps"` segfaults. **Reproduce on a second machine before filing.** |

Environment for all of them, unless a file says otherwise: pixelrag 0.4.0, Python 3.12.14, torch 2.16.0, transformers 5.27.1, peft 0.22.0, faiss-cpu 1.16.1, macOS 27.0 on an Apple M5 (16 GB).
