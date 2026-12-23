#!/usr/bin/env bash
# Run 3: finish answer generation and scoring. Every call is cached (indexes/llm_cache/),
# so calls that already ran are free; only the missing ones are sent.
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m eval.answers --run --top 5     # reader: every method x 60 questions
.venv/bin/python -m eval.judge                     # judge every answer
.venv/bin/python -m eval.score_answers             # metrics, numeric check, samples, examples
