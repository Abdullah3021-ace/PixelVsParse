#!/usr/bin/env bash
# Finish Method B: summarize every detected crop, embed the summaries, score B in both
# settings, refresh results/retrieval_summary.md, and list cases where a summary made B win.
# Needs ANTHROPIC_API_KEY in the environment or in a project-root .env (gitignored).
# Budget cap $10 is enforced inside summarize.py (dry-run estimate ~$0.32 for 1,080 crops).
set -euo pipefail
cd "$(dirname "$0")/../.."
.venv/bin/python -m methods.detect_summarize.summarize --dry-run
.venv/bin/python -m methods.detect_summarize.summarize
.venv/bin/python -m methods.detect_summarize.detect_summarize build
.venv/bin/python -m eval.score_retrieval --method B --summarize
.venv/bin/python -m eval.make_examples --b-wins
