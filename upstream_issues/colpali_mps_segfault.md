Loading ColQwen2.5 with `device_map="mps"` segfaults on Apple silicon

> **Before filing:** reproduce this on a second Mac, and with current peft. It was seen on one machine (Apple M5), and we haven't checked other models or peft 0.22.0. This likely belongs in huggingface/transformers (threaded weight loading), with a README tweak in colpali.

**What happens**

Following the colpali-engine README comment (`device_map="cuda:0",  # or "mps" if on Apple Silicon`), loading ColQwen2.5 with `device_map="mps"` exits with code 139 (segfault). The crash is in transformers' threaded weight loading (`core_model_loading`) while it materialises the LoRA weights on MPS. Loading on CPU and then moving to MPS works.

**Minimal repro**

```python
import torch
from colpali_engine.models import ColQwen2_5

m = ColQwen2_5.from_pretrained("vidore/colqwen2.5-v0.2", torch_dtype=torch.bfloat16, device_map="mps")              # exit 139
m = ColQwen2_5.from_pretrained("vidore/colqwen2.5-v0.2", torch_dtype=torch.bfloat16, device_map="cpu").to("mps")   # works
```

**Environment**

colpali-engine 0.3.18, torch 2.13.0, transformers 5.27.1, peft 0.20.0, Python 3.12.14, macOS 27.0 (Apple M5).

**Suggested fix**

- **transformers:** load sequentially, with no worker threads, when the target device is MPS, or expose an option to turn threaded loading off.
- **colpali-engine:** until that's fixed, change the README comment to load on CPU and then call `.to("mps")`.
