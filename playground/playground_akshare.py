"""Playground: akshare API testing and ticker grading MVP.

Usage: uv run python playground/playground_akshare.py

Output: playground/playground_akshare_output.json
"""

from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

from utils import (
    compute_returns,
    fetch_stock_hist,
    get_price_limit,
    get_trading_dates,
    load_trading_calendar,
    resolve_ticker,
)

# === Input Data ===
# news_timing: "intraday" (盘中) or "after_hours" (盘后)
# - intraday:     T0开盘买 → T1开盘卖, T-1收盘判断涨停开盘
# - after_hours:  T1开盘买 → T2开盘卖, T0收盘判断涨停开盘
NEWS_DATA = {
    "id": "NA",
    "news_date": "2026-01-08",
    "news_timing": "after_hours",
    "input": "NA",
    "predicted": [
        {"name": None, "code": "688017"},
        {"name": None, "code": "603728"},
        {"name": None, "code": "300580"},
        {"name": None, "code": "603667"},
        {"name": None, "code": "002472"},
    ],
    "criterion": "超预期+新增量+话题性: 波士顿动力量产Atlas首发，56自由度翻倍逻辑直接利好关节执行器（谐波减速器/空心杯电机/丝杠）",
    "expected": [
        {"name": "丰立智能", "code": None},
        {"name": "巨轮智能", "code": None},
    ],
}


def main() -> None:
    news_date = date.fromisoformat(NEWS_DATA["news_date"])
    news_timing = NEWS_DATA.get("news_timing", "after_hours")

    # Load trading calendar and calculate trading dates
    calendar = load_trading_calendar()
    dates = get_trading_dates(news_date, calendar)
    print("=" * 60)
    print(f"Playground: akshare API test for {NEWS_DATA['id']}")
    print(f"News date: {news_date} | Timing: {news_timing}")
    if news_timing == "intraday":
        print("Strategy: 盘中 - Buy T0 open, Sell T1 open (gap check vs T-1 close)")
    else:
        print("Strategy: 盘后 - Buy T1 open, Sell T2 open (gap check vs T0 close)")
    print(
        f"Trading dates: T-1={dates['t_minus1']}, T0={dates['t0']}, T1={dates['t1']}, T2={dates['t2']}"
    )
    print(f"Fetch range: {dates['t_minus1']} to {dates['t2']}")
    print("=" * 60)

    # === Section 1: Ticker Resolution & Validation ===
    print("\n[1] Ticker Resolution & Validation")
    all_tickers = []
    predicted_codes: set[str] = set()  # track predicted codes to detect matches

    print("  Predicted tickers (LLM output):")
    for t in NEWS_DATA["predicted"]:
        info = resolve_ticker(t.get("name"), t.get("code"))
        name_str = t.get("name", "N/A")
        code_str = t.get("code", "N/A")
        if info:
            print(f"    {name_str} / {code_str} → {info.code} ({info.name}) ✓")
            all_tickers.append(
                {
                    "code": info.code,
                    "name": info.name,
                    "valid": True,
                    "source": "predicted",
                    "matched": False,
                }
            )
            predicted_codes.add(info.code)
        else:
            print(f"    {name_str} / {code_str} → NOT FOUND ✗")
            all_tickers.append(
                {
                    "code": t.get("code"),
                    "name": t.get("name"),
                    "valid": False,
                    "source": "predicted",
                    "matched": False,
                }
            )

    print("  Expected tickers (human-labeled):")
    for t in NEWS_DATA["expected"]:
        info = resolve_ticker(t.get("name"), t.get("code"))
        name_str = t.get("name", "N/A")
        code_str = t.get("code", "N/A")
        if info:
            if info.code in predicted_codes:
                # Mark the matching predicted ticker instead of adding a duplicate
                for ticker in all_tickers:
                    if ticker["code"] == info.code and ticker["source"] == "predicted":
                        ticker["matched"] = True
                        break
                print(
                    f"    {name_str} / {code_str} → {info.code} ({info.name}) ✓ (matches predicted)"
                )
            else:
                print(f"    {name_str} / {code_str} → {info.code} ({info.name}) ✓")
                all_tickers.append(
                    {
                        "code": info.code,
                        "name": info.name,
                        "valid": True,
                        "source": "expected",
                        "matched": False,
                    }
                )
        else:
            print(f"    {name_str} / {code_str} → NOT FOUND ✗")
            all_tickers.append(
                {
                    "code": t.get("code"),
                    "name": t.get("name"),
                    "valid": False,
                    "source": "expected",
                    "matched": False,
                }
            )

    # === Section 2: Price Fetch for All Tickers ===
    print("\n[2] Price Fetch")
    results = []
    price_cache: dict[str, dict | None] = {}  # cache to avoid duplicate fetches
    for t in all_tickers:
        code = t.get("code")
        if not code:
            results.append({**t, "prices": None, "returns": None})
            continue

        limit_pct = get_price_limit(code)

        # Check cache first
        if code in price_cache:
            print(f"  {code} ({t['name']}) [limit={limit_pct * 100:.0f}%]... (cached)")
            prices = price_cache[code]
        else:
            print(
                f"  Fetching {code} ({t['name']}) [limit={limit_pct * 100:.0f}%]...",
                end=" ",
            )
            start = time.time()
            try:
                prices = fetch_stock_hist(code, dates["t_minus1"], dates["t2"])
            except Exception as e:
                print(f"ERROR: {e}")
                prices = None
            elapsed = time.time() - start
            if prices:
                print(f"{len(prices)} days in {elapsed:.2f}s")
            else:
                print("FAILED")
            price_cache[code] = prices
            time.sleep(
                0.3
            )  # throttle to ~3 req/sec; upstream sources may ban rapid requests

        if prices:
            returns = compute_returns(
                prices,
                news_timing=news_timing,
                t_minus1=dates["t_minus1"].isoformat(),
                t0=dates["t0"].isoformat(),
                t1=dates["t1"].isoformat(),
                t2=dates["t2"].isoformat(),
                limit_pct=limit_pct,
            )
        else:
            returns = None
        results.append(
            {**t, "prices": prices, "returns": returns, "limit_pct": limit_pct}
        )

    # === Section 3: Comparative Grade Output ===
    print("\n[3] Comparative Grade Output")
    print("-" * 80)
    print(
        f"{'Source':<10} {'Code':<8} {'Name':<10} {'Gap%':>8} {'Tradable':<8} {'Return%':>10} {'Failure':<14}"
    )
    print("-" * 80)

    for r in results:
        source = r["source"]
        if r.get("matched"):
            source = "predicted*"  # * indicates also in expected
        code = r["code"] or "N/A"
        name = r["name"][:8]
        ret_str, gap_str, trad_str, status = "N/A", "N/A", "No", "无数据"
        ret = r["returns"]
        if ret:
            return_pct = ret.get("return_pct")
            gap_pct = ret.get("gap_pct")
            ret_str = f"{return_pct:+.2f}" if return_pct is not None else "N/A"
            gap_str = f"{gap_pct:+.2f}" if gap_pct is not None else "N/A"
            trad_str = "Yes" if ret.get("可交易") else "No"
            status = ret.get("开盘一字") or ret.get("买入日") or "-"
        print(
            f"{source:<10} {code:<8} {name:<10} {gap_str:>8} {trad_str:<8} {ret_str:>10} {status:<14}"
        )

    print("-" * 80)
    print("  * = also in expected (matched)")

    # Summary - only count tradable returns
    expected_results = [r for r in results if r.get("source") == "expected"]
    predicted_results = [r for r in results if r.get("source") == "predicted"]
    expected_returns = [
        r["returns"]["return_pct"]
        for r in expected_results
        if r.get("returns")
        and r["returns"].get("可交易")
        and r["returns"].get("return_pct") is not None
    ]
    predicted_returns = [
        r["returns"]["return_pct"]
        for r in predicted_results
        if r.get("returns")
        and r["returns"].get("可交易")
        and r["returns"].get("return_pct") is not None
    ]
    print("\n[Summary]")
    avg_predicted: float | None = None
    avg_expected: float | None = None

    print(f"  Predicted: {len(predicted_returns)}/{len(predicted_results)} tradable")
    if predicted_returns:
        avg_predicted = sum(predicted_returns) / len(predicted_returns)
        print(f"  Predicted avg return: {avg_predicted:+.2f}%")
    else:
        print("  Predicted avg return: N/A")

    print(f"  Expected: {len(expected_returns)}/{len(expected_results)} tradable")
    if expected_returns:
        avg_expected = sum(expected_returns) / len(expected_returns)
        print(f"  Expected avg return: {avg_expected:+.2f}%")
    else:
        print("  Expected avg return: N/A")

    if avg_expected is not None and avg_predicted is not None:
        diff = avg_expected - avg_predicted
        if diff > 0:
            print(f"  → Human picks beat LLM by {diff:+.2f}%")
        else:
            print(f"  → LLM picks beat human by {-diff:+.2f}%")

    # === Dump to JSON for human review ===
    output_path = Path(__file__).parent / "playground_akshare_output.json"
    output = {
        "meta": {
            "news_id": NEWS_DATA["id"],
            "news_date": NEWS_DATA["news_date"],
            "news_timing": news_timing,
            "news_text": NEWS_DATA["input"],
            "strategy": (
                "intraday: T0 open → T1 open, gap check vs T-1 close"
                if news_timing == "intraday"
                else "after_hours: T1 open → T2 open, gap check vs T0 close"
            ),
            "dates": {
                "t_minus1": dates["t_minus1"].isoformat(),
                "t0": dates["t0"].isoformat(),
                "t1": dates["t1"].isoformat(),
                "t2": dates["t2"].isoformat(),
            },
        },
        "tickers": results,
        "summary": {
            "predicted_tradable": f"{len(predicted_returns)}/{len(predicted_results)}",
            "predicted_avg_return": avg_predicted,
            "expected_tradable": f"{len(expected_returns)}/{len(expected_results)}",
            "expected_avg_return": avg_expected,
        },
    }
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n[Saved] {output_path}")


if __name__ == "__main__":
    main()
