#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Calculate 实际流通市值 (Actual Free Float Market Cap) for A-shares.

Formula: 实际流通市值 = 流通市值 × (1 - 前十大流通股东占流通股比例之和)

Usage:
    python calc_actual_float.py status                   # Show database status
    python calc_actual_float.py fetch-spot              # Fetch spot data (skips if done)
    python calc_actual_float.py fetch-shareholders      # Fetch top 10 shareholders
    python calc_actual_float.py calculate               # Calculate actual float
    python calc_actual_float.py run                     # Run all steps sequentially

Options:
    --resume        Resume from checkpoint (for fetch-shareholders)
    --limit N       Only process first N stocks
"""

import argparse
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import akshare as ak
import pandas as pd
import requests
from tqdm import tqdm

DB_PATH = Path(__file__).parent / "ticker_master.sqlite3"


def get_db_connection():
    """Get SQLite database connection."""
    return sqlite3.connect(DB_PATH)


def init_db():
    """Initialize database tables."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Table: Spot data from stock_zh_a_spot_em
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ticker_master (
            代码 TEXT PRIMARY KEY,
            名称 TEXT,
            流通市值 REAL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Table: Track spot fetch progress
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS spot_fetch_status (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            total_expected INTEGER,
            fetched_count INTEGER,
            status TEXT,
            started_at TIMESTAMP,
            completed_at TIMESTAMP
        )
    """)

    # Table: Top 10 free float shareholders
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stock_free_top10 (
            代码 TEXT,
            报告期 TEXT,
            名次 INTEGER,
            股东名称 TEXT,
            持股数 REAL,
            占流通股比例 REAL,
            PRIMARY KEY (代码, 报告期, 名次)
        )
    """)

    # Table: Calculated actual free float
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stock_actual_float (
            代码 TEXT PRIMARY KEY,
            名称 TEXT,
            流通市值 REAL,
            前十大占比合计 REAL,
            实际流通市值 REAL,
            报告期 TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    print(f"Database: {DB_PATH}")


def to_em_symbol(code: str) -> str:
    """Convert stock code to Eastmoney format (e.g., 000002 -> sz000002)."""
    if code.startswith(("6", "9")):
        return f"sh{code}"
    else:
        return f"sz{code}"


def detect_report_date() -> str:
    """Detect the latest available report date from Eastmoney API."""
    print("Detecting latest report date...")
    url = "https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax"
    r = requests.get(url, params={"code": "SH600000"})
    data = r.json()

    if data.get("gdrs"):
        latest = data["gdrs"][0]["END_DATE"]  # "2025-09-30 00:00:00"
        report_date = latest.split()[0].replace("-", "")
        print(f"Latest available report date: {report_date}")
        return report_date

    raise ValueError("Could not detect report date")


# =============================================================================
# Phase 1: Fetch Spot Data
# =============================================================================


def get_spot_fetch_status():
    """Get current spot fetch status."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT status, fetched_count, total_expected FROM spot_fetch_status WHERE id = 1"
        )
        row = cursor.fetchone()
        if row:
            return {"status": row[0], "fetched_count": row[1], "total_expected": row[2]}
        return None
    finally:
        conn.close()


def update_spot_fetch_status(
    status: str, fetched_count: int = None, total_expected: int = None
):
    """Update spot fetch status."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM spot_fetch_status WHERE id = 1")
    exists = cursor.fetchone()

    if exists:
        if status == "completed":
            cursor.execute(
                "UPDATE spot_fetch_status SET status = ?, fetched_count = ?, completed_at = ? WHERE id = 1",
                (status, fetched_count, datetime.now().isoformat()),
            )
        else:
            cursor.execute(
                "UPDATE spot_fetch_status SET status = ?, fetched_count = ?, total_expected = ? WHERE id = 1",
                (status, fetched_count, total_expected),
            )
    else:
        cursor.execute(
            "INSERT INTO spot_fetch_status (id, status, fetched_count, total_expected, started_at) VALUES (1, ?, ?, ?, ?)",
            (status, fetched_count or 0, total_expected, datetime.now().isoformat()),
        )

    conn.commit()
    conn.close()


def fetch_spot_data():
    """Fetch spot data from ak.stock_zh_a_spot_em."""
    status = get_spot_fetch_status()
    if status and status["status"] == "completed":
        print(f"Spot data already complete ({status['fetched_count']} stocks)")
        return True

    print("Fetching spot data (ak.stock_zh_a_spot_em)...")

    update_spot_fetch_status("fetching")

    try:
        df = ak.stock_zh_a_spot_em()  # stock_zh_a_spot

        if df is None or df.empty:
            print("ERROR: No data returned from ak.stock_zh_a_spot_em")
            update_spot_fetch_status("failed", 0)
            return False

        # Select only needed columns
        columns_needed = ["代码", "名称", "流通市值"]
        missing = [c for c in columns_needed if c not in df.columns]
        if missing:
            print(f"ERROR: Missing columns: {missing}")
            update_spot_fetch_status("failed", len(df))
            return False

        df = df[columns_needed].copy()
        df["updated_at"] = datetime.now().isoformat()

        # Check for partial data (missing 流通市值)
        null_count = df["流通市值"].isnull().sum()
        if null_count > 0:
            print(f"WARNING: {null_count} stocks have null 流通市值")

        conn = get_db_connection()
        df.to_sql("ticker_master", conn, if_exists="replace", index=False)
        conn.close()

        update_spot_fetch_status("completed", len(df), len(df))
        print(f"Saved {len(df)} stocks to ticker_master")
        return True

    except Exception as e:
        print(f"ERROR: Failed to fetch spot data: {e}")
        update_spot_fetch_status("failed", 0)
        return False


# =============================================================================
# Phase 2: Fetch Shareholders
# =============================================================================


def get_processed_codes(report_date: str) -> set:
    """Get set of stock codes already processed for given report date."""
    conn = get_db_connection()
    try:
        df = pd.read_sql(
            "SELECT DISTINCT 代码 FROM stock_free_top10 WHERE 报告期 = ?",
            conn,
            params=[report_date],
        )
        return set(df["代码"].tolist())
    except Exception:
        return set()
    finally:
        conn.close()


def fetch_shareholders(report_date: str, resume: bool = True, limit: int = None):
    """Fetch top 10 free float shareholders for all stocks."""
    # Check spot data exists
    status = get_spot_fetch_status()
    if not status or status["status"] != "completed":
        print("ERROR: Spot data not available. Run 'fetch-spot' first.")
        return False

    conn = get_db_connection()

    # Get all stock codes from ticker_master
    spot_df = pd.read_sql("SELECT 代码, 名称 FROM ticker_master", conn)
    all_codes = spot_df["代码"].tolist()

    if not all_codes:
        print("ERROR: No stocks in ticker_master table")
        conn.close()
        return False

    if limit:
        all_codes = all_codes[:limit]

    # Skip already processed if resume mode
    if resume:
        processed = get_processed_codes(report_date)
        codes_to_fetch = [c for c in all_codes if c not in processed]
        print(
            f"Resume mode: {len(processed)} already processed, {len(codes_to_fetch)} remaining"
        )
    else:
        codes_to_fetch = all_codes

    if not codes_to_fetch:
        print("All stocks already processed")
        conn.close()
        return True

    print(f"Fetching top 10 shareholders for {len(codes_to_fetch)} stocks...")

    failed = []
    batch_data = []

    for code in tqdm(codes_to_fetch, desc="Fetching shareholders"):
        em_symbol = to_em_symbol(code)

        for attempt in range(3):
            try:
                df = ak.stock_gdfx_free_top_10_em(symbol=em_symbol, date=report_date)
                if df is not None and not df.empty:
                    df["代码"] = code
                    df["报告期"] = report_date
                    df = df[
                        [
                            "代码",
                            "报告期",
                            "名次",
                            "股东名称",
                            "持股数",
                            "占总流通股本持股比例",
                        ]
                    ]
                    df = df.rename(columns={"占总流通股本持股比例": "占流通股比例"})
                    batch_data.append(df)
                break
            except Exception as e:
                if attempt == 2:
                    failed.append((code, str(e)))
                time.sleep(0.5)

        # Checkpoint every 100 stocks
        if len(batch_data) >= 100:
            save_batch(conn, batch_data)
            batch_data = []

        time.sleep(0.3)

    # Save remaining batch
    if batch_data:
        save_batch(conn, batch_data)

    conn.close()

    if failed:
        print(f"\nFailed to fetch {len(failed)} stocks:")
        for code, err in failed[:10]:
            print(f"  {code}: {err}")
        if len(failed) > 10:
            print(f"  ... and {len(failed) - 10} more")

    return True


def save_batch(conn, batch_data):
    """Save a batch of shareholder data to database."""
    if not batch_data:
        return
    combined = pd.concat(batch_data, ignore_index=True)
    combined.to_sql("stock_free_top10", conn, if_exists="append", index=False)
    conn.commit()


# =============================================================================
# Phase 3: Calculate
# =============================================================================


def calculate_actual_float(report_date: str):
    """Calculate and save actual free float market cap."""
    # Check spot data exists
    status = get_spot_fetch_status()
    if not status or status["status"] != "completed":
        print("ERROR: Spot data not available. Run 'fetch-spot' first.")
        return False

    print("Calculating actual free float market cap...")
    conn = get_db_connection()

    # Get spot data from ticker_master
    spot_df = pd.read_sql("SELECT 代码, 名称, 流通市值 FROM ticker_master", conn)

    if spot_df.empty:
        print("ERROR: No data in ticker_master")
        conn.close()
        return False

    # Get sum of top 10 ratios per stock
    top10_sum = pd.read_sql(
        """
        SELECT 代码, SUM(占流通股比例) as 前十大占比合计
        FROM stock_free_top10
        WHERE 报告期 = ?
        GROUP BY 代码
        """,
        conn,
        params=[report_date],
    )

    if top10_sum.empty:
        print(f"WARNING: No shareholder data for report date {report_date}")
        print("Run 'fetch-shareholders' first.")

    # Merge and calculate
    result = spot_df.merge(top10_sum, on="代码", how="left")
    result["前十大占比合计"] = result["前十大占比合计"].fillna(0) / 100
    result["实际流通市值"] = result["流通市值"] * (1 - result["前十大占比合计"])
    result["报告期"] = report_date
    result["updated_at"] = datetime.now().isoformat()

    # Save results
    result = result[
        [
            "代码",
            "名称",
            "流通市值",
            "前十大占比合计",
            "实际流通市值",
            "报告期",
            "updated_at",
        ]
    ]
    result.to_sql("stock_actual_float", conn, if_exists="replace", index=False)

    conn.close()

    # Print summary
    valid = result[result["前十大占比合计"] > 0]
    print("\nResults saved to stock_actual_float table")
    print(f"  Total stocks: {len(result)}")
    print(f"  Stocks with shareholder data: {len(valid)}")
    if len(valid) > 0:
        print(f"  Average top 10 ratio: {valid['前十大占比合计'].mean():.2%}")
    print(f"  Total 流通市值: {result['流通市值'].sum() / 1e12:.2f} 万亿")
    print(f"  Total 实际流通市值: {result['实际流通市值'].sum() / 1e12:.2f} 万亿")

    return True


# =============================================================================
# Status
# =============================================================================


def show_status():
    """Show database status and summary statistics."""
    if not DB_PATH.exists():
        print(f"Database not found: {DB_PATH}")
        return False

    conn = get_db_connection()
    cursor = conn.cursor()

    print(f"Database: {DB_PATH}\n")

    # Table row counts
    tables = [
        "ticker_master",
        "spot_fetch_status",
        "stock_free_top10",
        "stock_actual_float",
    ]
    print("=" * 60)
    print("Table Row Counts")
    print("=" * 60)
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"  {table:<25} {count:>10,}")

    # Spot fetch status
    cursor.execute(
        "SELECT status, fetched_count, started_at, completed_at FROM spot_fetch_status WHERE id = 1"
    )
    row = cursor.fetchone()
    print("\n" + "=" * 60)
    print("Spot Fetch Status")
    print("=" * 60)
    if row:
        status, count, started, completed = row
        print(f"  Status:    {status}")
        print(f"  Count:     {count:,}")
        print(f"  Started:   {started}")
        print(f"  Completed: {completed}")
    else:
        print("  No fetch status recorded")

    # Ticker master stats
    cursor.execute("SELECT COUNT(*) FROM ticker_master")
    ticker_count = cursor.fetchone()[0]

    if ticker_count > 0:
        print("\n" + "=" * 60)
        print("Float Market Cap Summary (ticker_master)")
        print("=" * 60)
        cursor.execute("""
            SELECT
                SUM(流通市值) / 1e12,
                AVG(流通市值) / 1e9,
                MAX(流通市值) / 1e12,
                MIN(流通市值) / 1e6
            FROM ticker_master
        """)
        total, avg, max_cap, min_cap = cursor.fetchone()
        print(f"  Total:   {total:,.2f} T CNY")
        print(f"  Average: {avg:,.2f} B CNY")
        print(f"  Max:     {max_cap:,.2f} T CNY")
        print(f"  Min:     {min_cap:,.2f} M CNY")

        # Top 10 by market cap
        print("\n" + "=" * 60)
        print("Top 10 by Float Market Cap")
        print("=" * 60)
        cursor.execute("""
            SELECT 代码, 名称, 流通市值 / 1e12 as cap_t
            FROM ticker_master
            ORDER BY 流通市值 DESC
            LIMIT 10
        """)
        for code, name, cap in cursor.fetchall():
            print(f"  {code}  {name:<10} {cap:>8.2f} T")

        # Distribution by market
        print("\n" + "=" * 60)
        print("Distribution by Market")
        print("=" * 60)
        cursor.execute("""
            SELECT
                CASE
                    WHEN 代码 LIKE '60%' THEN 'SH Main (60xxxx)'
                    WHEN 代码 LIKE '68%' THEN 'STAR (68xxxx)'
                    WHEN 代码 LIKE '00%' THEN 'SZ Main (00xxxx)'
                    WHEN 代码 LIKE '30%' THEN 'ChiNext (30xxxx)'
                    WHEN 代码 LIKE '83%' OR 代码 LIKE '87%' OR 代码 LIKE '43%' THEN 'BSE (8x/4x)'
                    WHEN 代码 LIKE '92%' THEN 'BSE (92xxxx)'
                    ELSE 'Other'
                END as market,
                COUNT(*) as cnt,
                COALESCE(SUM(流通市值), 0) / 1e12 as cap_t
            FROM ticker_master
            GROUP BY market
            ORDER BY cap_t DESC
        """)
        print(f"  {'Market':<20} {'Count':>8} {'Cap (T)':>10}")
        print(f"  {'-' * 20} {'-' * 8} {'-' * 10}")
        for market, cnt, cap in cursor.fetchall():
            print(f"  {market:<20} {cnt:>8,} {cap:>10.2f}")

    # Shareholder data stats
    cursor.execute("SELECT COUNT(DISTINCT 代码) FROM stock_free_top10")
    sh_count = cursor.fetchone()[0]
    if sh_count > 0:
        print("\n" + "=" * 60)
        print("Shareholder Data (stock_free_top10)")
        print("=" * 60)
        cursor.execute(
            "SELECT COUNT(*), COUNT(DISTINCT 代码), COUNT(DISTINCT 报告期) FROM stock_free_top10"
        )
        total_rows, unique_codes, unique_dates = cursor.fetchone()
        print(f"  Total records:  {total_rows:,}")
        print(f"  Unique stocks:  {unique_codes:,}")
        print(f"  Report periods: {unique_dates}")
        cursor.execute(
            "SELECT DISTINCT 报告期 FROM stock_free_top10 ORDER BY 报告期 DESC LIMIT 3"
        )
        dates = [r[0] for r in cursor.fetchall()]
        if dates:
            print(f"  Latest dates:   {', '.join(dates)}")

    # Actual float stats
    cursor.execute("SELECT COUNT(*) FROM stock_actual_float WHERE 前十大占比合计 > 0")
    af_count = cursor.fetchone()[0]
    if af_count > 0:
        print("\n" + "=" * 60)
        print("Actual Float Results (stock_actual_float)")
        print("=" * 60)
        cursor.execute("""
            SELECT
                COUNT(*),
                SUM(流通市值) / 1e12,
                SUM(实际流通市值) / 1e12,
                AVG(前十大占比合计) * 100
            FROM stock_actual_float
            WHERE 前十大占比合计 > 0
        """)
        cnt, total_float, actual_float, avg_ratio = cursor.fetchone()
        print(f"  Stocks with data:     {cnt:,}")
        print(f"  Total 流通市值:       {total_float:,.2f} T CNY")
        print(f"  Total 实际流通市值:   {actual_float:,.2f} T CNY")
        print(f"  Avg top 10 ratio:     {avg_ratio:.2f}%")

    conn.close()
    return True


# =============================================================================
# CLI
# =============================================================================


def cmd_status(args):
    return 0 if show_status() else 1


def cmd_fetch_spot(args):
    init_db()
    success = fetch_spot_data()
    return 0 if success else 1


def cmd_fetch_shareholders(args):
    init_db()
    report_date = detect_report_date()
    success = fetch_shareholders(report_date, resume=args.resume, limit=args.limit)
    return 0 if success else 1


def cmd_calculate(args):
    init_db()
    report_date = detect_report_date()
    success = calculate_actual_float(report_date)
    return 0 if success else 1


def cmd_run(args):
    """Run all steps sequentially."""
    init_db()

    print("=" * 50)
    print("Step 1: Fetch spot data")
    print("=" * 50)
    if not fetch_spot_data():
        print("Failed at step 1")
        return 1

    print("\n" + "=" * 50)
    print("Step 2: Fetch shareholders")
    print("=" * 50)
    report_date = detect_report_date()
    if not fetch_shareholders(report_date, resume=args.resume, limit=args.limit):
        print("Failed at step 2")
        return 1

    print("\n" + "=" * 50)
    print("Step 3: Calculate")
    print("=" * 50)
    if not calculate_actual_float(report_date):
        print("Failed at step 3")
        return 1

    print("\nDone!")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Calculate actual free float market cap",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # status
    p_status = subparsers.add_parser("status", help="Show database status and summary")
    p_status.set_defaults(func=cmd_status)

    # fetch-spot
    p_spot = subparsers.add_parser(
        "fetch-spot", help="Fetch spot data (ak.stock_zh_a_spot_em)"
    )
    p_spot.set_defaults(func=cmd_fetch_spot)

    # fetch-shareholders
    p_sh = subparsers.add_parser("fetch-shareholders", help="Fetch top 10 shareholders")
    p_sh.add_argument("--resume", action="store_true", help="Resume from checkpoint")
    p_sh.add_argument("--limit", type=int, help="Limit number of stocks")
    p_sh.set_defaults(func=cmd_fetch_shareholders)

    # calculate
    p_calc = subparsers.add_parser("calculate", help="Calculate actual free float")
    p_calc.set_defaults(func=cmd_calculate)

    # run (all steps)
    p_run = subparsers.add_parser("run", help="Run all steps sequentially")
    p_run.add_argument("--resume", action="store_true", help="Resume from checkpoints")
    p_run.add_argument("--limit", type=int, help="Limit number of stocks")
    p_run.set_defaults(func=cmd_run)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
