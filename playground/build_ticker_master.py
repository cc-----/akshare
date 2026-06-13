#!/usr/bin/env python3
"""Build ticker_master table from AKShare A-share data."""

import sqlite3
from pathlib import Path

import akshare as ak

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "ticker_master.sqlite3"


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    print("Fetching A-share data from AKShare...")
    df = ak.stock_zh_a_spot_em()

    conn = sqlite3.connect(str(DB_PATH))
    df.to_sql("ticker_master", conn, if_exists="replace", index=False)
    conn.close()

    print(f"Inserted {len(df)} tickers into {DB_PATH}")


if __name__ == "__main__":
    main()
