# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AKShare is a Python library for fetching financial data from various Chinese and international data sources. It provides a unified interface to access stock, futures, options, bonds, funds, forex, crypto, and macroeconomic data.

## Local toolchain: uv

This fork uses **uv** as the local toolchain, layered on top of upstream's **setuptools**
build — we do **not** change upstream's `pyproject.toml`/`setup.py`, so upstream merges stay
conflict-free. `pyproject.toml` is consumed only as the **dependency manifest**; `uv sync`
installs this repo's `akshare/` (editable) plus its runtime deps so `import akshare` works.
`uv.lock` is committed for reproducible envs. We **never build a wheel locally** — wheel build
+ PyPI publish are handled by upstream's release CI.

## Development Commands

```bash
# Install uv (one-time)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create/refresh the local env: repo's akshare (editable) + runtime deps
uv sync

# Run a playground script against the repo's akshare
uv run python playground/playground_akshare.py

# Add dev tooling (ruff, sphinx, pre-commit, ...) from the `dev` extra.
# NOTE: dev deps are an optional-dependency *extra*, so a bare `uv sync` omits them.
uv sync --extra dev

# Lint & format with Ruff (matches CI)
uv run ruff format .
uv run ruff check .

# Run tests. pytest is NOT in the `dev` extra (CI installs it separately),
# so bring it in ad-hoc rather than editing upstream's pyproject:
uv run --with pytest pytest

# Run a specific test
uv run --with pytest pytest tests/test_func.py::test_path_func
```

## Architecture

### Package Structure

The `akshare/` package is organized by asset class/data domain:
- `stock/`, `stock_feature/`, `stock_fundamental/`, `stock_a/` - Stock market data
- `futures/`, `futures_derivative/` - Futures market data
- `option/` - Options data
- `bond/` - Bond market data
- `fund/` - Mutual fund data
- `index/` - Index data
- `economic/` - Macroeconomic data (China, US, EU, etc.)
- `currency/`, `forex/`, `fx/` - Currency and forex data
- `crypto/` - Cryptocurrency data

### Key Patterns

1. **Central exports**: All public functions are imported and exported from `akshare/__init__.py`. When adding new data functions, they must be imported there.

2. **Function naming**: Functions follow `{asset}_{market}_{data_type}_{source}` pattern, e.g., `stock_zh_a_hist` (Chinese A-share historical data).

3. **Data sources**: Each module typically scrapes from specific websites. The source URL is documented in the module docstring. Common sources include:
   - 东方财富 (Eastmoney) - `_em` suffix
   - 新浪财经 (Sina Finance) - `_sina` suffix
   - 同花顺 (THS) - `_ths` suffix

4. **Return type**: Functions return `pandas.DataFrame` with Chinese column headers.

5. **Constants**: Module-specific constants (URLs, payloads) are kept in `cons.py` files within each subdirectory.

## Code Style

- Uses Ruff for formatting (88 char line length, Black-compatible; Ruff `target-version = py313`)
- Supports Python 3.9-3.14; local dev pins 3.12 via `.python-version`; CI tests 3.11-3.14
- `akshare/__init__.py` is excluded from Ruff linting (5800+ lines containing version changelog and all public function imports)

## Adding New Data Functions

1. Create the function in the appropriate asset subdirectory under `akshare/`
2. Import and export the function from `akshare/__init__.py`
3. Function should return a `pandas.DataFrame` with Chinese column headers
4. Document the data source URL in the module docstring

## Data Files

The package includes embedded data files (JSON, pickle, JS, ZIP) in `akshare/data/`. These are bundled in the published wheel via setuptools `[tool.setuptools.package-data]` (handled by upstream's release CI, not built locally).
