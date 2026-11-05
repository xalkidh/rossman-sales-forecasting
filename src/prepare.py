"""Build the modelling table used by all notebooks and models."""
import sqlite3
from pathlib import Path

import pandas as pd

DB = Path(__file__).resolve().parents[1] / "db" / "rossmann.db"
MIN_OPEN_STORES = 500    # below this, practically all stores are closed
MIN_OPEN_SHARE = 0.95    # below this, closures are partial (regional holidays)
MIN_ROWS_BALANCED = 941  # 934 stores with 942 rows + 1 store with 941 rows

# Stores with (almost) complete history; the 180 stores with the H2 2014 gap are excluded
BALANCED = ("(SELECT store_id FROM sales GROUP BY store_id "
            f"HAVING COUNT(*) >= {MIN_ROWS_BALANCED})")


def build_series(db_path=DB, balanced=False):
    """Daily chain-level table; target y is NaN on excluded days.
    balanced=True uses only stores with a complete history (robustness check)."""
    con = sqlite3.connect(db_path)
    if balanced:
        daily = pd.read_sql(f"""
            SELECT date,
                   SUM(sales)          AS total_sales,
                   COUNT(*)            AS stores_open,
                   SUM(promo)          AS stores_on_promo,
                   AVG(school_holiday) AS school_share
            FROM sales
            WHERE open = 1 AND sales > 0 AND store_id IN {BALANCED}
            GROUP BY date""", con, parse_dates=["date"], index_col="date")
        present = pd.read_sql(f"""
            SELECT date, COUNT(*) AS stores_present
            FROM sales WHERE store_id IN {BALANCED}
            GROUP BY date""", con, parse_dates=["date"], index_col="date")
    else:
        daily = pd.read_sql("SELECT * FROM v_daily_total", con,
                            parse_dates=["date"], index_col="date")
        present = pd.read_sql(
            "SELECT date, COUNT(*) AS stores_present FROM sales GROUP BY date",
            con, parse_dates=["date"], index_col="date")
    con.close()

    df = daily.join(present)
    df["open_share"] = df["stores_open"] / df["stores_present"]
    df["sales_per_store"] = df["total_sales"] / df["stores_open"]
    # Promo is chain-wide (no mixed days), so a 0.5 cut-off gives a clean 0/1 flag
    df["promo"] = (df["stores_on_promo"] / df["stores_open"] > 0.5).astype(int)
    df["dow"] = df.index.dayofweek
    df["modelled"] = ((df["stores_open"] > MIN_OPEN_STORES)
                      & (df["open_share"] >= MIN_OPEN_SHARE))

    # Target is NaN on excluded days; exogenous columns stay complete
    df["y"] = df["sales_per_store"].where(df["modelled"])
    df = df.asfreq("D")
    return df[["y", "promo", "school_share", "open_share",
               "stores_open", "dow", "modelled"]]


if __name__ == "__main__":
    s = build_series()
    print(len(s), "days,", int(s["modelled"].sum()), "modelled")