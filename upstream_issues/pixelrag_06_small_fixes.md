Three small fixes: log filter `KeyError: 'req'`, `serve --device mps`, unused LM-head logits in `embed_cpu`

Three small, independent things, bundled to save you triage time. Happy to split them up or send PRs.

**1. Request-id log filter raises `KeyError: 'req'` on every log line**

`pixelrag_serve/api.py` adds `_RequestIDFilter` to the root *logger* and sets the format to `... [%(req)s] %(message)s`. Logger filters run only for records logged on that logger itself, not for records that propagate up from child loggers (`search_api`, `uvicorn`, ...). Those records reach the handler without `req`, so every line prints `--- Logging error --- ... KeyError: 'req'` instead of the message. That noise hid other errors from us.

```python
import logging
class F(logging.Filter):
    def filter(self, r): r.req = "-"; return True
logging.getLogger().addFilter(F())
logging.basicConfig(format="[%(req)s] %(message)s")
logging.getLogger("child").warning("hi")      # --- Logging error --- KeyError: 'req'
```

Fix: attach the filter to the root *handlers* after `basicConfig` (`for h in logging.getLogger().handlers: h.addFilter(...)`), or use `logging.Formatter(fmt, defaults={"req": "-"})` (Python ≥ 3.10).

**2. `serve --device` has no `mps`**

`index build` embeds on MPS (`device: auto`), but `serve` accepts only `--device cpu|cuda`, so on a Mac queries are encoded on the CPU in fp32. In our setup that took 6.8 s for the first query and 0.58 s after that, against about 0.1 s per query on MPS.

Fix: add `mps` (and `auto`) to the choices, with the same dtype logic as `embed_cpu` (fp16 on MPS). In our check, fp16 query vectors on MPS matched fp32 on CPU to cosine ≥ 0.99999, with identical top-1 pages on 60/60 questions.

**3. `embed_cpu` computes LM-head logits it then discards**

`pixelrag_embed/embed_cpu.py` (around line 199) runs `model(**inputs, output_hidden_states=True)` on `Qwen3VLForConditionalGeneration` and keeps only `hidden_states[-1]`. That also applies the LM head to every token (vocab 151,936 × hidden 2,048), creating a `[n_tokens, 151936]` logits tensor: about 0.3 GB in fp16 for a ~1,000-token page. Reusing the same pattern for batches of text chunks pushed a 16 GB machine into heavy swap.

```python
o1 = model(**inputs, output_hidden_states=True).hidden_states[-1]
o2 = model.model(**inputs).last_hidden_state      # skips the LM head
assert (o1 - o2).abs().max() == 0                  # bit-identical (transformers 5.27.1)
```

Fix: use `model.model(**inputs).last_hidden_state`, as `pixelrag_serve.api._encode_queries` already does for queries.

**Environment**

pixelrag 0.4.0, torch 2.16.0, transformers 5.27.1, Python 3.12.14, macOS 27.0 (Apple M5).
