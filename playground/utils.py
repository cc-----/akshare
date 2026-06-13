"""Utilities for playground scripts: ticker lookup, trading calendar, price limits, data fetching."""

from __future__ import annotations

import json
import sqlite3
from collections import namedtuple
from datetime import date, timedelta
from pathlib import Path

import akshare as ak

# Ticker master database (built by build_ticker_master.py)
DB_PATH = Path(__file__).parent / "ticker_master.sqlite3"

# Cache database for stock history
CACHE_DB = Path(__file__).parent / "cache.sqlite3"


def _init_cache_db() -> None:
    """Create cache table if not exists."""
    with sqlite3.connect(str(CACHE_DB)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS stock_hist_cache (
                key TEXT PRIMARY KEY,
                value TEXT,
                created_at TEXT
            )
        """)


def _get_cached_days(code: str, dates: list[str]) -> dict[str, dict]:
    """Get cached data for specific dates. Returns {date: data} for found dates."""
    if not dates:
        return {}
    _init_cache_db()
    placeholders = ",".join("?" * len(dates))
    keys = [f"{code}:{d}" for d in dates]
    with sqlite3.connect(str(CACHE_DB)) as conn:
        cur = conn.execute(
            f"SELECT key, value FROM stock_hist_cache WHERE key IN ({placeholders})",
            keys,
        )
        rows = cur.fetchall()
    # Extract date from key (code:date -> date)
    return {row[0].split(":")[1]: json.loads(row[1]) for row in rows}


def _set_cached_days(code: str, data: dict[str, dict]) -> None:
    """Store individual days in cache. data is {date: day_data}."""
    if not data:
        return
    _init_cache_db()
    from datetime import datetime

    now = datetime.now().isoformat()
    with sqlite3.connect(str(CACHE_DB)) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO stock_hist_cache (key, value, created_at) VALUES (?, ?, ?)",
            [(f"{code}:{d}", json.dumps(v), now) for d, v in data.items()],
        )


def clear_hist_cache() -> int:
    """Clear all cached history (for maintenance). Returns rows deleted."""
    _init_cache_db()
    with sqlite3.connect(str(CACHE_DB)) as conn:
        cur = conn.execute("DELETE FROM stock_hist_cache")
        return cur.rowcount


TickerInfo = namedtuple("TickerInfo", ["code", "name"])


_VALID_COLUMNS = frozenset(("代码", "名称"))


def lookup_ticker(column: str, value: str) -> TickerInfo | None:
    """Lookup ticker by column (代码 or 名称). Returns TickerInfo or None."""
    if column not in _VALID_COLUMNS:
        raise ValueError(f"Invalid column: {column}")
    with sqlite3.connect(str(DB_PATH)) as conn:
        cur = conn.execute(
            f"SELECT 代码, 名称 FROM ticker_master WHERE {column} = ?", (value,)
        )
        row = cur.fetchone()
    return TickerInfo(code=row[0], name=row[1]) if row else None


def resolve_ticker(
    name: str | None = None, code: str | None = None
) -> TickerInfo | None:
    """Resolve ticker using name first, then code. Returns TickerInfo or None."""
    if name and (info := lookup_ticker("名称", name)):
        return info
    if code:
        return lookup_ticker("代码", code)
    return None


def load_trading_calendar() -> set[str]:
    """Load trading calendar from akshare data (YYYYMMDD format)."""
    calendar_path = Path(__file__).parent.parent / "akshare/file_fold/calendar.json"
    return set(json.load(calendar_path.open(encoding="utf-8")))


def find_trading_day(d: date, direction: int, calendar: set[str]) -> date:
    """Find nearest trading day in given direction (-1=prev, +1=next).

    Args:
        d: Starting date
        direction: -1 for previous, +1 for next
        calendar: Set of trading dates in YYYYMMDD format
    """
    while d.strftime("%Y%m%d") not in calendar:
        d += timedelta(days=direction)
    return d


def get_trading_dates(news_date: date, calendar: set[str]) -> dict[str, date]:
    """Get T-1, T0, T1, T2 trading days relative to news_date.

    T0 is the news_date itself (or next trading day if weekend/holiday).
    """
    t0 = find_trading_day(news_date, direction=1, calendar=calendar)
    # T-1: previous trading day before T0
    t_minus1 = find_trading_day(t0 - timedelta(days=1), direction=-1, calendar=calendar)
    # T1: next trading day after T0
    t1 = find_trading_day(t0 + timedelta(days=1), direction=1, calendar=calendar)
    # T2: next trading day after T1
    t2 = find_trading_day(t1 + timedelta(days=1), direction=1, calendar=calendar)
    return {"t_minus1": t_minus1, "t0": t0, "t1": t1, "t2": t2}


def get_price_limit(code: str) -> float:
    """Return daily price limit based on board type.

    Main board (00xxxx, 60xxxx): 10%
    ChiNext (300xxx), STAR (688xxx): 20%
    BSE (8xxxxx, 43xxxx, 92xxxx): 30%
    """
    if code.startswith(("300", "688")):
        return 0.20
    if code.startswith(("8", "43", "92")):
        return 0.30
    return 0.10


def _get_trading_days_in_range(start: date, end: date, calendar: set[str]) -> list[str]:
    """Get trading days in range as YYYY-MM-DD strings."""
    days = []
    d = start
    while d <= end:
        if d.strftime("%Y%m%d") in calendar:
            days.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return days


# Module-level calendar cache
_calendar_cache: set[str] | None = None


def _get_calendar() -> set[str]:
    """Get trading calendar, cached at module level."""
    global _calendar_cache
    if _calendar_cache is None:
        _calendar_cache = load_trading_calendar()
    return _calendar_cache


def fetch_stock_hist(code: str, start: date, end: date) -> dict | None:
    """Fetch daily OHLCV for a ticker. Returns dict with date keys, or None if empty.

    Results are cached per-date in SQLite to avoid repeated API calls.
    """
    calendar = _get_calendar()
    trading_days = _get_trading_days_in_range(start, end, calendar)

    if not trading_days:
        return None

    # Check cache for all trading days
    cached = _get_cached_days(code, trading_days)
    if len(cached) == len(trading_days):
        # All days cached
        return cached if cached else None

    # Fetch from API (fetches full range, caches individual dates)
    df = ak.stock_zh_a_hist(
        symbol=code,
        period="daily",
        start_date=start.strftime("%Y%m%d"),
        end_date=end.strftime("%Y%m%d"),
        adjust="qfq",
    )
    if df.empty:
        return None

    result = {
        str(row["日期"])[:10]: {
            "open": row["开盘"],
            "high": row["最高"],
            "low": row["最低"],
            "close": row["收盘"],
            "volume": row["成交量"],
            "change_pct": row.get("涨跌幅"),
        }
        for _, row in df.iterrows()
    }
    _set_cached_days(code, result)
    return result


def detect_close_status(day_data: dict | None, limit_pct: float = 0.10) -> str | None:
    """Detect day's closing status from OHLCV data.

    Returns status string, or None if normal trading.
    """
    if day_data is None:
        return "无数据"
    if day_data["volume"] == 0:
        return "停牌"
    change = day_data.get("change_pct")
    if change is None:
        return None
    # 0.1% tolerance for price rounding (e.g., 10% limit -> 9.9% threshold)
    threshold = (limit_pct - 0.001) * 100
    if change >= threshold:
        return "收盘涨停"
    if change <= -threshold:
        return "收盘跌停"
    return None


def detect_open_limit(
    prev_close: float | None, curr_open: float | None, limit_pct: float = 0.10
) -> str | None:
    """Detect if opening price gaps to limit (can't buy/sell).

    Returns "一字涨停" (can't buy), "一字跌停" (can't sell), or None.
    """
    if not prev_close or curr_open is None:
        return None
    gap_pct = (curr_open - prev_close) / prev_close
    # 0.1% tolerance for price rounding (e.g., 10% limit -> 9.9% threshold)
    threshold = limit_pct - 0.001
    if gap_pct >= threshold:
        return "一字涨停"
    if gap_pct <= -threshold:
        return "一字跌停"
    return None


def compute_returns(
    prices: dict,
    news_timing: str,
    t_minus1: str | None,
    t0: str,
    t1: str,
    t2: str | None,
    limit_pct: float = 0.10,
) -> dict:
    """Compute returns based on news timing.

    Intraday (盘中):  T0开盘买 → T1开盘卖, T-1收盘判断涨停开盘
    After-hours (盘后): T1开盘买 → T2开盘卖, T0收盘判断涨停开盘
    """
    if news_timing == "intraday":
        prev_close_date, buy_date, sell_date = t_minus1, t0, t1
    else:
        prev_close_date, buy_date, sell_date = t0, t1, t2

    # Get price data
    d_prev = prices.get(prev_close_date) if prev_close_date else None
    d_buy = prices.get(buy_date) if buy_date else None
    d_sell = prices.get(sell_date) if sell_date else None

    prev_close = d_prev["close"] if d_prev else None
    buy_open = d_buy["open"] if d_buy else None
    sell_open = d_sell["open"] if d_sell else None

    open_limit = detect_open_limit(prev_close, buy_open, limit_pct=limit_pct)

    # Tradable: no open limit, have buy/sell data, not suspended
    is_tradable = (
        open_limit is None
        and d_buy is not None
        and d_sell is not None
        and d_buy.get("volume", 0) > 0
    )

    # Compute return if tradable
    return_pct = None
    if is_tradable and buy_open and sell_open:
        return_pct = (sell_open - buy_open) / buy_open * 100

    # Compute gap percentage
    gap_pct = None
    if prev_close and buy_open:
        gap_pct = (buy_open - prev_close) / prev_close * 100

    return {
        "return_pct": return_pct,
        "buy_date": buy_date,
        "sell_date": sell_date,
        "开盘一字": open_limit,  # 一字涨停/跌停 = 无法买入/卖出
        "可交易": is_tradable,
        "买入日": detect_close_status(d_buy, limit_pct=limit_pct),  # 收盘状态
        "卖出日": detect_close_status(d_sell, limit_pct=limit_pct),  # 收盘状态
        "gap_pct": gap_pct,
    }
