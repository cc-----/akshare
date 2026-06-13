# Repository Guidelines

## Project Structure & Module Organization

- `akshare/`: main Python package. Modules are organized by domain (e.g., `akshare/stock/`, `akshare/bond/`, `akshare/futures/`) plus shared helpers in `akshare/utils/` and bundled datasets in `akshare/datasets.py`.
- `tests/`: pytest tests (keep new tests close to the behavior you change).
- `docs/`: Sphinx documentation source and build tooling.
- `assets/`: images and other static assets used by docs/README.
- `.github/workflows/`: CI (lint + tests) definitions.

When adding a new data interface, place it in the most specific subpackage and follow existing naming patterns (snake_case; source/provider suffixes like `_em`, `_sina`, `_xq` where applicable).

## Build, Test, and Development Commands

This repo uses `uv` (see `uv.lock`) as the local toolchain on top of upstream's
**setuptools** build, and pins a default Python in `.python-version`. We do not modify
upstream's `pyproject.toml`/`setup.py`; wheel build + publish are upstream CI's job.

- `uv python install 3.12`: install the pinned interpreter (optional if already present).
- `uv sync`: create/update the local environment (repo's akshare editable + runtime deps).
- `uv sync --extra dev`: add dev tooling (ruff, sphinx, pre-commit) from the `dev` extra.
  A bare `uv sync` omits these, since dev deps are an optional-dependency extra.
- `uv run --with pytest pytest`: run the test suite (pytest is not in the `dev` extra).
- `uv run ruff check .`: run lint checks.
- `uv run ruff format .`: apply formatting.

Docs:
- `cd docs && pip install -r requirements.txt && make html`: build HTML docs into `docs/build/html/`.

## Coding Style & Naming Conventions

- Python: 4-space indentation, line length 88, double quotes (enforced by Ruff format in `pyproject.toml`).
- Prefer small, focused functions; avoid side effects at import time.
- `akshare/__init__.py` is intentionally large and excluded from Ruff checks—edit it only when you truly need to change public exports.

## Testing Guidelines

- Framework: `pytest`.
- Naming: `tests/test_*.py`, functions `test_*`.
- Prefer deterministic tests (mock network calls where practical); include a minimal regression test when fixing a bug.

## Commit & Pull Request Guidelines

- Commit messages generally follow Conventional Commits (enforced via `pre-commit` commit-msg hook): e.g., `fix: ...`, `feat(stock): ...`, `docs: ...`.
- PRs should include: clear description, linked issue (if any), data source/endpoint notes, and how you verified (`uv run pytest`, `uv run ruff check .`). Add docs updates when user-facing behavior changes.
