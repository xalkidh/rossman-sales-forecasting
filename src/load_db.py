"""Load Rossmann CSVs into a SQLite database with basic cleaning."""
import sqlite3
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
DB = Path("db/rossmann.db")

SCHEMA = """
DROP VIEW  IF EXISTS v_sales_clean;
DROP VIEW  IF EXISTS v_daily_total;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS stores;

CREATE TABLE stores (
    store_id                    INTEGER PRIMARY KEY,
    store_type                  TEXT,
    assortment                  TEXT,
    competition_distance        REAL,
    competition_open_since_month INTEGER,
    competition_open_since_year  INTEGER,
    promo2                      INTEGER,
    promo2_since_week           INTEGER,
    promo2_since_year           INTEGER,
    promo_interval              TEXT
);

CREATE TABLE sales (
    store_id        INTEGER NOT NULL,
    date            TEXT    NOT NULL,   -- ISO format YYYY-MM-DD
    day_of_week     INTEGER,
    sales           REAL,
    customers       INTEGER,
    open            INTEGER,
    promo           INTEGER,
    state_holiday   TEXT,               -- 0 = none, a/b/c = holiday types
    school_holiday  INTEGER,
    PRIMARY KEY (store_id, date),
    FOREIGN KEY (store_id) REFERENCES stores(store_id)
);

CREATE INDEX idx_sales_date ON sales(date);

-- Only days where the store was open and actually sold something
CREATE VIEW v_sales_clean AS
SELECT * FROM sales WHERE open = 1 AND sales > 0;

-- Total chain sales per day (basis for the time-series models)
CREATE VIEW v_daily_total AS
SELECT date,
       SUM(sales)   AS total_sales,
       COUNT(*)     AS stores_open,
       SUM(promo)   AS stores_on_promo,
       MAX(CASE WHEN state_holiday <> '0' THEN 1 ELSE 0 END) AS state_holiday,
       MAX(school_holiday) AS school_holiday,
       AVG(school_holiday) AS school_share
FROM v_sales_clean
GROUP BY date;
"""


def main():
    # StateHoliday has mixed types (0 and '0' and a/b/c) -> read as string
    train = pd.read_csv(RAW / "train.csv", dtype={"StateHoliday": str}, parse_dates=["Date"])
    store = pd.read_csv(RAW / "store.csv")

    # --- cleaning / data quality log ---
    print(f"train rows: {len(train):,} | stores: {train['Store'].nunique()}")
    print(f"date range: {train['Date'].min().date()} -> {train['Date'].max().date()}")
    print(f"closed days (Open=0): {(train['Open'] == 0).sum():,}")
    print(f"open but zero sales: {((train['Open'] == 1) & (train['Sales'] == 0)).sum():,}")
    print("missing values in store.csv:\n", store.isna().sum()[store.isna().sum() > 0])

    train["Date"] = train["Date"].dt.strftime("%Y-%m-%d")
    train["StateHoliday"] = train["StateHoliday"].astype(str)

    train.columns = ["store_id", "day_of_week", "date", "sales", "customers",
                     "open", "promo", "state_holiday", "school_holiday"]
    train = train[["store_id", "date", "day_of_week", "sales", "customers",
                   "open", "promo", "state_holiday", "school_holiday"]]
    store.columns = ["store_id", "store_type", "assortment", "competition_distance",
                     "competition_open_since_month", "competition_open_since_year",
                     "promo2", "promo2_since_week", "promo2_since_year", "promo_interval"]

    DB.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.executescript(SCHEMA)
        store.to_sql("stores", con, if_exists="append", index=False)
        train.to_sql("sales", con, if_exists="append", index=False, chunksize=50_000)
        n = con.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
        c = con.execute("SELECT COUNT(*) FROM v_sales_clean").fetchone()[0]
        print(f"\nLoaded {n:,} rows into sales ({c:,} in clean view)")


if __name__ == "__main__":
    main()