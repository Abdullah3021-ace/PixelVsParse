Single-file `source.path` indexes 0 documents, then the build fails in FAISS

Hi, and thanks for PixelRAG! I followed the README's "index a PDF and search it locally" example, and the build fails with an error that doesn't point at the cause.

**What happens**

With `source.path` set to a single file (as in the README), `pixelrag index build` logs `Rendering 0 documents`. Two stages later it fails in FAISS with `No shard files found!` (exit 1).

The cause is in `pixelrag_index/sources/local.py`: `LocalSource.__init__` lists files with `sorted(self.path.rglob("*"))`, and `rglob` on a file path yields nothing.

**Minimal repro**

```bash
mkdir t && cd t
curl -L -o paper.pdf https://raw.githubusercontent.com/StarTrail-org/PixelRAG/main/assets/pixelrag-paper.pdf
cat > pixelrag.yaml <<'YAML'
source:
  type: local
  path: ./paper.pdf
embed:
  model: Qwen/Qwen3-VL-Embedding-2B
  device: auto
output: ./paper_index
YAML
pixelrag index build      # "Rendering 0 documents" ... "No shard files found!"
```

Pointing `path` at a folder that contains the PDF works.

**Environment**

pixelrag 0.4.0, Python 3.12.14, macOS 27.0 (Apple M5). The cause is platform-independent.

**Suggested fix**

1. Accept a file in `LocalSource`: `files = [self.path] if self.path.is_file() else sorted(self.path.rglob("*"))`.
2. Stop right after rendering when 0 documents were found, with a clear message such as "source.path matched no supported files", instead of failing in FAISS.

Happy to open a PR if that helps.
