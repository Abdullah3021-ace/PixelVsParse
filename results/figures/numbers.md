# Numbers on the figures

Every number drawn, the JSON value it was drawn from, and an independent recount from the raw rows (judged answers + label overrides; stored retrieval hits against the current gold pages; reader cost summed from reader_*.jsonl).

| figure | label | source | JSON value | recount | ok |
|---|---|---|---|---|---|
| accuracy | 80% | answer_metrics.methods.C2.all | 48/60 | 48/60 | yes |
| accuracy | 48/60 | answer_metrics.methods.C2.all | 48/60 | 48/60 | yes |
| accuracy | 77% | answer_metrics.methods.E.all | 46/60 | 46/60 | yes |
| accuracy | 46/60 | answer_metrics.methods.E.all | 46/60 | 46/60 | yes |
| accuracy | 72% | answer_metrics.methods.D.all | 43/60 | 43/60 | yes |
| accuracy | 43/60 | answer_metrics.methods.D.all | 43/60 | 43/60 | yes |
| accuracy | 68% | answer_metrics.methods.C1.all | 41/60 | 41/60 | yes |
| accuracy | 41/60 | answer_metrics.methods.C1.all | 41/60 | 41/60 | yes |
| accuracy | 67% | answer_metrics.methods.A.all | 40/60 | 40/60 | yes |
| accuracy | 40/60 | answer_metrics.methods.A.all | 40/60 | 40/60 | yes |
| accuracy | 67% | answer_metrics.methods.B.all | 40/60 | 40/60 | yes |
| accuracy | 40/60 | answer_metrics.methods.B.all | 40/60 | 40/60 | yes |
| accuracy | 98% (59/60) | answer_metrics.methods.ORACLE.all | 59/60 | 59/60 | yes |
| accuracy | 80% | answer_metrics.methods.C2.all | 48/60 | 48/60 | yes |
| accuracy | 67% | answer_metrics.methods.A.all | 40/60 | 40/60 | yes |
| accuracy | p = 0.096 | paired_stats.C2_vs_A.mcnemar_p | 0.09625 | 0.09625 (13/5 discordant) | yes |
| by_type | 63% | answer_metrics.methods.A.text | 12/19 | 12/19 | yes |
| by_type | 12/19 | answer_metrics.methods.A.text | 12/19 | 12/19 | yes |
| by_type | 58% | answer_metrics.methods.B.text | 11/19 | 11/19 | yes |
| by_type | 11/19 | answer_metrics.methods.B.text | 11/19 | 11/19 | yes |
| by_type | 68% | answer_metrics.methods.D.text | 13/19 | 13/19 | yes |
| by_type | 13/19 | answer_metrics.methods.D.text | 13/19 | 13/19 | yes |
| by_type | 58% | answer_metrics.methods.C1.text | 11/19 | 11/19 | yes |
| by_type | 11/19 | answer_metrics.methods.C1.text | 11/19 | 11/19 | yes |
| by_type | 68% | answer_metrics.methods.C2.text | 13/19 | 13/19 | yes |
| by_type | 13/19 | answer_metrics.methods.C2.text | 13/19 | 13/19 | yes |
| by_type | 58% | answer_metrics.methods.E.text | 11/19 | 11/19 | yes |
| by_type | 11/19 | answer_metrics.methods.E.text | 11/19 | 11/19 | yes |
| by_type | 100% | answer_metrics.methods.ORACLE.text | 19/19 | 19/19 | yes |
| by_type | 80% | answer_metrics.methods.A.table | 20/25 | 20/25 | yes |
| by_type | 20/25 | answer_metrics.methods.A.table | 20/25 | 20/25 | yes |
| by_type | 88% | answer_metrics.methods.B.table | 22/25 | 22/25 | yes |
| by_type | 22/25 | answer_metrics.methods.B.table | 22/25 | 22/25 | yes |
| by_type | 56% | answer_metrics.methods.D.table | 14/25 | 14/25 | yes |
| by_type | 14/25 | answer_metrics.methods.D.table | 14/25 | 14/25 | yes |
| by_type | 64% | answer_metrics.methods.C1.table | 16/25 | 16/25 | yes |
| by_type | 16/25 | answer_metrics.methods.C1.table | 16/25 | 16/25 | yes |
| by_type | 76% | answer_metrics.methods.C2.table | 19/25 | 19/25 | yes |
| by_type | 19/25 | answer_metrics.methods.C2.table | 19/25 | 19/25 | yes |
| by_type | 84% | answer_metrics.methods.E.table | 21/25 | 21/25 | yes |
| by_type | 21/25 | answer_metrics.methods.E.table | 21/25 | 21/25 | yes |
| by_type | 96% | answer_metrics.methods.ORACLE.table | 24/25 | 24/25 | yes |
| by_type | 50% | answer_metrics.methods.A.chart | 8/16 | 8/16 | yes |
| by_type | 8/16 | answer_metrics.methods.A.chart | 8/16 | 8/16 | yes |
| by_type | 44% | answer_metrics.methods.B.chart | 7/16 | 7/16 | yes |
| by_type | 7/16 | answer_metrics.methods.B.chart | 7/16 | 7/16 | yes |
| by_type | 100% | answer_metrics.methods.D.chart | 16/16 | 16/16 | yes |
| by_type | 16/16 | answer_metrics.methods.D.chart | 16/16 | 16/16 | yes |
| by_type | 88% | answer_metrics.methods.C1.chart | 14/16 | 14/16 | yes |
| by_type | 14/16 | answer_metrics.methods.C1.chart | 14/16 | 14/16 | yes |
| by_type | 100% | answer_metrics.methods.C2.chart | 16/16 | 16/16 | yes |
| by_type | 16/16 | answer_metrics.methods.C2.chart | 16/16 | 16/16 | yes |
| by_type | 88% | answer_metrics.methods.E.chart | 14/16 | 14/16 | yes |
| by_type | 14/16 | answer_metrics.methods.E.chart | 14/16 | 14/16 | yes |
| by_type | 100% | answer_metrics.methods.ORACLE.chart | 16/16 | 16/16 | yes |
| cost_vs_accuracy | 3.6x | cost ratio C2/A (answer_metrics) | 3.6 | 3.578 | yes |
| cost_vs_accuracy | 67% | answer_metrics.methods.A.all | 40/60 | 40/60 | yes |
| cost_vs_accuracy | $0.014 | answer_metrics.methods.A.usd_reader/60 | 0.01410 | 0.01410 | yes |
| cost_vs_accuracy | 67% | answer_metrics.methods.B.all | 40/60 | 40/60 | yes |
| cost_vs_accuracy | $0.021 | answer_metrics.methods.B.usd_reader/60 | 0.02090 | 0.02090 | yes |
| cost_vs_accuracy | 72% | answer_metrics.methods.D.all | 43/60 | 43/60 | yes |
| cost_vs_accuracy | $0.050 | answer_metrics.methods.D.usd_reader/60 | 0.05022 | 0.05022 | yes |
| cost_vs_accuracy | 68% | answer_metrics.methods.C1.all | 41/60 | 41/60 | yes |
| cost_vs_accuracy | $0.050 | answer_metrics.methods.C1.usd_reader/60 | 0.05040 | 0.05040 | yes |
| cost_vs_accuracy | 80% | answer_metrics.methods.C2.all | 48/60 | 48/60 | yes |
| cost_vs_accuracy | $0.050 | answer_metrics.methods.C2.usd_reader/60 | 0.05046 | 0.05046 | yes |
| cost_vs_accuracy | 77% | answer_metrics.methods.E.all | 46/60 | 46/60 | yes |
| cost_vs_accuracy | $0.060 | answer_metrics.methods.E.usd_reader/60 | 0.06008 | 0.06008 | yes |
| cost_vs_accuracy | 98% | answer_metrics.methods.ORACLE.all | 59/60 | 59/60 | yes |
| cost_vs_accuracy | $0.017 | answer_metrics.methods.ORACLE.usd_reader/60 | 0.01651 | 0.01651 | yes |
| example_chart | 22% | reader_C2.chart_03.answer / gold | 22% | – | yes |
| retrieval_settings | 62% | retrieval_metrics.open.E.all.hit5 | 0.6167 | 37/60 | yes |
| retrieval_settings | 37/60 | retrieval_metrics.open.E.all.hit5 | 0.6167 | 37/60 | yes |
| retrieval_settings | 72% | retrieval_metrics.company.E.all.hit5 | 0.7167 | 43/60 | yes |
| retrieval_settings | 43/60 | retrieval_metrics.company.E.all.hit5 | 0.7167 | 43/60 | yes |
| retrieval_settings | 55% | retrieval_metrics.open.C2.all.hit5 | 0.5500 | 33/60 | yes |
| retrieval_settings | 33/60 | retrieval_metrics.open.C2.all.hit5 | 0.5500 | 33/60 | yes |
| retrieval_settings | 72% | retrieval_metrics.company.C2.all.hit5 | 0.7167 | 43/60 | yes |
| retrieval_settings | 43/60 | retrieval_metrics.company.C2.all.hit5 | 0.7167 | 43/60 | yes |
| retrieval_settings | 67% | retrieval_metrics.open.B.all.hit5 | 0.6667 | 40/60 | yes |
| retrieval_settings | 40/60 | retrieval_metrics.open.B.all.hit5 | 0.6667 | 40/60 | yes |
| retrieval_settings | 68% | retrieval_metrics.company.B.all.hit5 | 0.6833 | 41/60 | yes |
| retrieval_settings | 41/60 | retrieval_metrics.company.B.all.hit5 | 0.6833 | 41/60 | yes |
| retrieval_settings | 62% | retrieval_metrics.open.D.all.hit5 | 0.6167 | 37/60 | yes |
| retrieval_settings | 37/60 | retrieval_metrics.open.D.all.hit5 | 0.6167 | 37/60 | yes |
| retrieval_settings | 68% | retrieval_metrics.company.D.all.hit5 | 0.6833 | 41/60 | yes |
| retrieval_settings | 41/60 | retrieval_metrics.company.D.all.hit5 | 0.6833 | 41/60 | yes |
| retrieval_settings | 52% | retrieval_metrics.open.C1.all.hit5 | 0.5167 | 31/60 | yes |
| retrieval_settings | 31/60 | retrieval_metrics.open.C1.all.hit5 | 0.5167 | 31/60 | yes |
| retrieval_settings | 63% | retrieval_metrics.company.C1.all.hit5 | 0.6333 | 38/60 | yes |
| retrieval_settings | 38/60 | retrieval_metrics.company.C1.all.hit5 | 0.6333 | 38/60 | yes |
| retrieval_settings | 57% | retrieval_metrics.open.A.all.hit5 | 0.5667 | 34/60 | yes |
| retrieval_settings | 34/60 | retrieval_metrics.open.A.all.hit5 | 0.5667 | 34/60 | yes |
| retrieval_settings | 62% | retrieval_metrics.company.A.all.hit5 | 0.6167 | 37/60 | yes |
| retrieval_settings | 37/60 | retrieval_metrics.company.A.all.hit5 | 0.6167 | 37/60 | yes |
