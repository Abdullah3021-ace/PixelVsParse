# Paired comparisons: % correct (company filter, after overrides)

60 questions, every method answered all of them. Difference = first minus second, in percentage points. 95% CI = paired bootstrap (10,000 resamples of the 60 questions, seed 0). McNemar p = exact two-sided test on the questions where exactly one of the two is correct ("only first" / "only second"). p values are unadjusted; the last column is Holm-adjusted over the 10 non-oracle comparisons.

| Comparison | correct (of 60) | difference | 95% CI | only first / only second | McNemar p | Holm p |
|---|---|---:|---|---:|---:|---:|
| Detect + summarize vs Text RAG | 40 vs 40 | 0.0 | -10.0 to +10.0 | 5 / 5 | 1.00 | 1.00 |
| PixelRAG vs Text RAG | 41 vs 40 | +1.7 | -11.7 to +15.0 | 9 / 8 | 1.00 | 1.00 |
| PixelRAG + LoRA vs Text RAG | 48 vs 40 | +13.3 | 0.0 to +26.7 | 13 / 5 | 0.096 | 0.87 |
| ColQwen2.5 vs Text RAG | 43 vs 40 | +5.0 | -10.0 to +20.0 | 12 / 9 | 0.66 | 1.00 |
| Hybrid vs Text RAG | 46 vs 40 | +10.0 | -3.3 to +23.3 | 11 / 5 | 0.21 | 1.00 |
| PixelRAG vs Detect + summarize | 41 vs 40 | +1.7 | -13.3 to +16.7 | 12 / 11 | 1.00 | 1.00 |
| PixelRAG + LoRA vs Detect + summarize | 48 vs 40 | +13.3 | 0.0 to +28.3 | 14 / 6 | 0.12 | 0.92 |
| ColQwen2.5 vs Detect + summarize | 43 vs 40 | +5.0 | -10.0 to +20.0 | 13 / 10 | 0.68 | 1.00 |
| Hybrid vs Detect + summarize | 46 vs 40 | +10.0 | -3.3 to +23.3 | 11 / 5 | 0.21 | 1.00 |
| PixelRAG + LoRA vs PixelRAG | 48 vs 41 | +11.7 | +5.0 to +20.0 | 7 / 0 | 0.016 | 0.16 |
| Oracle (gold pages) vs Text RAG | 59 vs 40 | +31.7 | +20.0 to +43.3 | 19 / 0 | <0.001 | reference |
| Oracle (gold pages) vs Detect + summarize | 59 vs 40 | +31.7 | +20.0 to +43.3 | 19 / 0 | <0.001 | reference |
