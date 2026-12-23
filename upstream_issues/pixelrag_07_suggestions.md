Suggestions: configurable embedding width, stable document ids, quieter FAISS warning

Not bugs, just three things we noticed while indexing financial PDFs (10-Ks and slide decks). Feel free to close if they're out of scope.

1. **Configurable embedding width.** `embed_cpu._clamp_width` shrinks every page to at most 875 px wide (`_MAX_CHUNK_WIDTH`), so a US Letter page is embedded at about 868 × 1120 (~100 dpi). A config option would make it easy to test denser renders for small-print tables.
2. **Stable document ids.** `article_id` is the position in the sorted file list, so adding or removing a PDF renumbers every document. Hits also carry `url`, which is stable. A sentence in the docs saying to key results on `url` (or a hash-based id) would help.
3. **FAISS k-means warning on tiny corpora.** A 35-page index prints FAISS's "please provide at least 39 training points" warning. With nlist = 36 and the default nprobe = 128, search is exhaustive anyway, so the warning is harmless, but it reads like an error. Skipping IVF training below a size threshold, or a one-line note in the log, would avoid the scare.

pixelrag 0.4.0, Python 3.12.14, macOS 27.0 (Apple M5).
