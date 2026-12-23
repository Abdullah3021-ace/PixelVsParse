README quick start: `pixelrag serve` needs the `[serve]` extra and doesn't look inside `--index-dir`

Two small things that stop the README quick start at the `pixelrag serve` step.

**1. The install line lacks the serve dependencies**

The README installs `pixelrag[index,pdf]` and then runs `pixelrag serve`. fastapi and uvicorn come only with the `serve` (or `all`) extra, so serve cannot start.

```bash
uv venv --python 3.12 && uv pip install 'pixelrag[index,pdf]'
python -c "import fastapi"     # ModuleNotFoundError
```

Suggested fix: change the README to `pixelrag[index,pdf,serve]`. Optionally, have `pixelrag serve` catch the ImportError and print that install command.

**2. `serve` looks for `articles.json` and `tiles/` in the current folder, not in `--index-dir`**

`pixelrag index build` writes `articles.json` and `tiles/` inside its output folder. In `pixelrag_serve/api.py` (`main()`), `--articles-json` and `--tiles-dir` default to `./articles.json` and `./tiles`. So the README command `pixelrag serve --index-dir ./paper_index` fails with `FileNotFoundError: './articles.json'`, unless you happen to run it from inside the index folder.

Suggested fix: when `--articles-json` / `--tiles-dir` (and their env vars) are not given, default to `<index-dir>/articles.json` and `<index-dir>/tiles`. Fall back to the current folder only if those don't exist.

**Environment**

pixelrag 0.4.0, Python 3.12.14, macOS 27.0 (Apple M5).
