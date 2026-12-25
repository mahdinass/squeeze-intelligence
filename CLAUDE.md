# Working in this repository

## Git and GitHub authorship

- Never list Claude as an author or co-author. No `Co-Authored-By: Claude` trailers, no
  "Generated with Claude Code" lines and no Claude session links in commits or pull requests.
- Commits are authored and committed by the person whose work it is, using their own GitHub identity.

## Research rules

- Data from 2025-01-01 onward is the final test. It is used once, at the end of phase 1.
  `squeeze.data.load` hides it by default. Do not pass `include_final_test=True` while exploring.
- Features may only use information available at the time of the forecast.
- Report negative and inconclusive results as plainly as positive ones.
- Keep the direction open: when a finding suggests a better approach, write it down and propose it.

## Commands

- Build the dataset: `python scripts/build_dataset.py`
- Experiments: see the README
- Tests: `pytest`
- Lint: `ruff check . && ruff format --check .`
