# Working in this repository

## Git and GitHub authorship

- Never list Claude as an author or co-author. No `Co-Authored-By: Claude` trailers, no
  "Generated with Claude Code" lines and no Claude session links in commits or pull requests.
- The README says openly that AI was used. Keep that statement accurate.
- Commits are authored and committed by the person whose work it is, using their own GitHub identity.

## Research rules

- Data from 2025-01-01 to 2026-11-30 was the final test for crypto and US stocks and has been used
  (docs/final-test-plan.md, docs/final-test-plan-stocks.md). `squeeze.data.load` still hides it by default. Never tune anything on it:
  a fair test of a new idea needs data from December 2026 onward.
- Features may only use information available at the time of the forecast.
- Report negative and inconclusive results as plainly as positive ones.
- Keep the direction open: when a finding suggests a better approach, write it down and propose it.

## Commands

- Build the dataset: `python scripts/build_dataset.py`
- Refresh everything and rebuild the dashboard: `scripts/update.sh`
- The public website is site/, written by scripts/build_site.py. Never publish dashboard/, which holds Yahoo prices.
- Files in `forecasts/` are a dated record. Never change or delete one.
- Experiments: docs/reproduce.md
- Tests: `pytest`
- Lint: `ruff check . && ruff format --check .`
