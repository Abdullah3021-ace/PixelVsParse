No way to apply the LoRA adapter when building an index (and none on CPU/MPS)

The paper's setup applies the LoRA adapter to both pages and queries, but the documented build path can't apply it to pages.

**What happens**

- `pixelrag index build` (`pixelrag_index/pipelines.py`, stage 3) never passes an adapter to the embedder, and the config has no field for one.
- With `device: cpu | mps | auto`, the build runs `pixelrag_embed.embed_cpu`, which has no adapter argument at all.
- Only the CUDA embedder (`pixelrag_embed.embed --adapter`, direct_gpu backend) supports one.

So on a Mac, or with the documented build command anywhere, the adapter index can't be built. Even with the serve flag fixed (see the `--peft-adapter` issue), the adapter would reach the queries but not the pages.

**Minimal repro**

```bash
pixelrag index build --help                 # no adapter option; the config schema has no adapter field either
python -m pixelrag_embed.embed_cpu --help   # no --adapter
```

**Environment**

pixelrag 0.4.0, Python 3.12.14, macOS 27.0 (Apple M5, MPS).

**Suggested fix**

- Add `embed.adapter` to the build config and pass it through to both embedders.
- Give `embed_cpu` the same `--adapter` handling as `embed.py`, including its key remap.

Our workaround was to merge the adapter into the inner model, save a full checkpoint (about 4 GB), and pass that as the model for both the build and the queries. It works, but it's not obvious, and a user following the CLI would silently get the base model.
