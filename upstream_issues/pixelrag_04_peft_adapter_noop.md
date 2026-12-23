`serve --peft-adapter` silently loads no weights from the published LoRA adapter

`pixelrag serve --peft-adapter` with the adapter linked from the README (`Chrisyichuan/wiki-screenshot-embedding-lora`, `lora_vit/ckpt200`) runs without error, but it serves the base model unchanged. This one is easy to miss, because results look plausible.

**What happens**

`pixelrag_serve/api.py` (around line 700) applies the adapter to the outer model:

```python
model = Qwen3VLForConditionalGeneration.from_pretrained(...)
model = PeftModel.from_pretrained(model, adapter_path)
model = model.merge_and_unload()
```

The adapter was trained on the inner `Qwen3VLModel`, so its keys are `base_model.model.language_model.*` and `base_model.model.visual.*`. On `Qwen3VLForConditionalGeneration` those modules live under `model.*`.

- peft only logs `Found missing adapter keys ...`, and loads none of the adapter weights.
- `merge_and_unload()` then merges freshly initialised LoRA layers whose B matrices are zero. Max |Δ| over all weights is 0.0.
- Serve answers with the base model and doesn't report it.

The CUDA embedder already handles this: `pixelrag_embed/embed.py` (`--adapter`, direct_gpu backend) remaps the keys with `re.sub(r"^(base_model\.model\.)(language_model\.|visual\.)", r"\1model.\2", k)` before `set_peft_model_state_dict`. The serve path just didn't get the same fix.

**Minimal repro**

```python
import torch
from huggingface_hub import snapshot_download
from peft import PeftModel
from transformers import Qwen3VLForConditionalGeneration as M

a = snapshot_download("Chrisyichuan/wiki-screenshot-embedding-lora", allow_patterns="lora_vit/ckpt200/*") + "/lora_vit/ckpt200"
base = M.from_pretrained("Qwen/Qwen3-VL-Embedding-2B", dtype=torch.float32)
w = base.model.language_model.layers[0].self_attn.q_proj.weight.detach().clone()
merged = PeftModel.from_pretrained(base, a).merge_and_unload()   # what serve does; warns "Found missing adapter keys"
print((merged.model.language_model.layers[0].self_attn.q_proj.weight - w).abs().max())   # 0.0: nothing merged
```

Applying the adapter to the inner model, `PeftModel.from_pretrained(base.model, a).merge_and_unload()`, does change the language-model and vision weights (max |Δ| around 1e-4).

**Environment**

pixelrag 0.4.0, peft 0.22.0, transformers 5.27.1, torch 2.16.0, Python 3.12.14, macOS 27.0 (Apple M5).

**Suggested fix**

1. Apply the adapter to `model.model` (the inner `Qwen3VLModel`), or reuse the key remap from `embed.py`.
2. After merging, assert that some weights changed, and fail loudly if none did. That check would catch this in any code path that loads an adapter.

For context, this mattered in our benchmark: with the adapter actually applied to both pages and queries, answer accuracy went from 41/60 to 48/60 on our financial-PDF question set. See also the companion issue about applying the adapter during `index build`.
