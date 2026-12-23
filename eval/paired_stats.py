"""Run 4: paired comparisons of answer accuracy (company filter, after label overrides).

    .venv/bin/python -m eval.paired_stats

For each pair of methods, on the same 60 questions:
    difference   % correct of the first method minus % correct of the second (percentage points)
    95% CI       paired bootstrap: 10,000 resamples of the 60 questions with replacement
                 (numpy default_rng(0), one shared index matrix for every pair), percentile interval
    McNemar p    exact two-sided McNemar test: a binomial test (p = 0.5) on the discordant
                 questions, b = first right & second not, c = second right & first not,
                 p = min(1, 2 * P(X <= min(b, c))), X ~ Binomial(b + c, 0.5)
"Correct" means final label CORRECT; PARTIAL, WRONG and NOT FOUND all count as not correct.
p values are not adjusted for multiple comparisons; the Holm-adjusted value is stored too.

Writes results/paired_stats.json and results/paired_stats.md. No API calls.
"""

from __future__ import annotations

import json
from math import comb
from pathlib import Path

import numpy as np

from eval.score_answers import apply_overrides, load

ROOT = Path(__file__).resolve().parents[1]
NAMES = {"A": "Text RAG", "B": "Detect + summarize", "C1": "PixelRAG", "C2": "PixelRAG + LoRA",
         "D": "ColQwen2.5", "E": "Hybrid", "ORACLE": "Oracle (gold pages)"}
PAIRS = ([(m, "A") for m in ["B", "C1", "C2", "D", "E"]]
         + [(m, "B") for m in ["C1", "C2", "D", "E"]]
         + [("C2", "C1")]
         + [("ORACLE", "A"), ("ORACLE", "B")])  # reference rows: headroom over the two text methods
N_BOOT, SEED = 10_000, 0


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, running = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def main():
    judged = load("judged")
    overrides = apply_overrides(judged)
    ids = sorted(r["id"] for r in judged["A"])
    correct = {}
    for m, rows in judged.items():
        lab = {r["id"]: r["label"] for r in rows}
        assert sorted(lab) == ids, f"{m}: question set differs"
        correct[m] = np.array([lab[i] == "CORRECT" for i in ids], dtype=float)

    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(ids), size=(N_BOOT, len(ids)))
    out = []
    for x, y in PAIRS:
        d = correct[x] - correct[y]
        boot = d[idx].mean(axis=1)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        b = int(((correct[x] == 1) & (correct[y] == 0)).sum())
        c = int(((correct[x] == 0) & (correct[y] == 1)).sum())
        out.append({"first": x, "second": y, "first_correct": int(correct[x].sum()),
                    "second_correct": int(correct[y].sum()), "n": len(ids),
                    "diff_pp": 100 * float(d.mean()), "ci95_pp": [100 * float(lo), 100 * float(hi)],
                    "first_only": b, "second_only": c, "mcnemar_p": mcnemar_exact(b, c)})
    main_rows = [r for r in out if r["first"] != "ORACLE"]
    for r, p in zip(main_rows, holm([r["mcnemar_p"] for r in main_rows])):
        r["holm_p"] = p
    res = {"note": "Company-filter answers after results/label_overrides.json. Correct = final label CORRECT. "
                   f"Paired bootstrap: {N_BOOT} resamples of the questions, numpy default_rng({SEED}), percentile CI. "
                   "Exact two-sided McNemar on the discordant questions. holm_p: Holm adjustment over the "
                   f"{len(main_rows)} non-oracle comparisons.",
           "overrides_applied": overrides, "pairs": out}
    json.dump(res, open(ROOT / "results" / "paired_stats.json", "w"), indent=2)

    def fd(x):  # signed, one decimal, no "-0.0"
        x = round(x, 1) + 0.0
        return "0.0" if x == 0 else f"{x:+.1f}"

    def fp(p):
        return "<0.001" if p < 0.001 else f"{p:.3f}" if p < 0.1 else f"{p:.2f}"

    L = ["# Paired comparisons: % correct (company filter, after overrides)", "",
         f"60 questions, every method answered all of them. Difference = first minus second, in percentage points. "
         f"95% CI = paired bootstrap ({N_BOOT:,} resamples of the 60 questions, seed {SEED}). "
         "McNemar p = exact two-sided test on the questions where exactly one of the two is correct "
         "(\"only first\" / \"only second\"). p values are unadjusted; the last column is Holm-adjusted over the "
         f"{len(main_rows)} non-oracle comparisons.", "",
         "| Comparison | correct (of 60) | difference | 95% CI | only first / only second | McNemar p | Holm p |",
         "|---|---|---:|---|---:|---:|---:|"]
    for r in out:
        L.append(f"| {NAMES[r['first']]} vs {NAMES[r['second']]} | {r['first_correct']} vs {r['second_correct']} | "
                 f"{fd(r['diff_pp'])} | {fd(r['ci95_pp'][0])} to {fd(r['ci95_pp'][1])} | "
                 f"{r['first_only']} / {r['second_only']} | {fp(r['mcnemar_p'])} | "
                 f"{fp(r['holm_p']) if 'holm_p' in r else 'reference'} |")
    (ROOT / "results" / "paired_stats.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
