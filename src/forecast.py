"""Final forecast for 2015-08-01 to 2015-09-17 (Mon-Sat), per open store
and as a chain total for the 856 stores that appear in test.csv."""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from src.prepare import DB, build_series
from src.models import sarimax_interval

# Final model: regression with Christmas ramp, no ARMA terms, 80% interval
FINAL = dict(kind="xmas", order=(0, 0, 0), alpha=0.2)
PARTIAL_OPEN_SHARE = 0.95   # same rule as in training


def load_future():
    """Daily future table from test.csv: promo flag and number of open stores."""
    test = pd.read_csv(ROOT / "data" / "raw" / "test.csv", parse_dates=["Date"])
    n_stores = test["Store"].nunique()
    # Store 622 has 11 missing Open values on Mon-Sat; assumed open
    test["Open"] = test["Open"].fillna(1)
    g = test.groupby("Date")
    fut = pd.DataFrame({"open_stores": g["Open"].sum(),
                        "promo_share": g["Promo"].mean()})
    fut["dow"] = fut.index.day_of_week
    # Promo must be chain-wide on Mon-Sat for a 0/1 flag to be valid
    mon_sat = fut[fut["dow"] < 6]
    assert mon_sat["promo_share"].isin([0.0, 1.0]).all(), "mixed promo days in test.csv"
    fut["promo"] = (fut["promo_share"] > 0.5).astype(int)
    fut["open_share"] = fut["open_stores"] / n_stores
    return fut, test["Store"].unique()


def store_scale(store_ids):
    """Sales per open store-day of the test stores relative to all stores
    (Mon-Sat, Aug 2014 - Jul 2015). The model is trained on all stores."""
    ids = ",".join(str(int(i)) for i in store_ids)
    con = sqlite3.connect(DB)
    r = pd.read_sql(f"""
        SELECT AVG(CASE WHEN store_id IN ({ids}) THEN sales END) AS test_avg,
               AVG(sales) AS all_avg
        FROM sales
        WHERE open = 1 AND sales > 0 AND day_of_week < 7
          AND date BETWEEN '2014-08-01' AND '2015-07-31'""", con)
    con.close()
    return float(r["test_avg"][0] / r["all_avg"][0])


def main():
    df = build_series()
    fut, store_ids = load_future()
    scale = store_scale(store_ids)

    # Forecast the full contiguous 48 days (no ARMA terms, so days are
    # independent), then drop Sundays, which the model never saw
    pred, lo, hi = sarimax_interval(df, fut, **FINAL)
    out = fut.assign(pred=pred, lo=lo, hi=hi)
    out = out[out["dow"] < 6].copy()

    out["scale"] = scale
    for c in ("pred", "lo", "hi"):
        out[f"{c}_per_store"] = out[c] * scale
    out["total_base"] = out["pred_per_store"] * out["open_stores"]
    out["total_low"] = out["lo_per_store"] * out["open_stores"]
    out["total_high"] = out["hi_per_store"] * out["open_stores"]
    out["partial_closure"] = out["open_share"] < PARTIAL_OPEN_SHARE
    out = out.drop(columns=["pred", "lo", "hi", "promo_share"])

    path = ROOT / "reports" / "forecast_base.csv"
    out.to_csv(path, index_label="date")

    ok = out[~out["partial_closure"]]
    print(f"scale factor (856 test stores vs all): {scale:.4f}")
    print(f"{len(out)} Mon-Sat days, {len(ok)} excluding partial closures:",
          out.index[out["partial_closure"]].strftime("%Y-%m-%d").tolist())
    print(f"promo days: {int(ok['promo'].sum())} of {len(ok)}")
    print(f"total base: {ok['total_base'].sum():,.0f}")
    print(f"sum of daily bounds (conservative): "
          f"{ok['total_low'].sum():,.0f} - {ok['total_high'].sum():,.0f}")
    print(f"mean interval width: "
          f"{((ok['hi_per_store'] - ok['lo_per_store']) / ok['pred_per_store']).mean():.1%}")
    print(out[["promo", "open_stores", "pred_per_store",
               "lo_per_store", "hi_per_store"]].head(8).round(0))


if __name__ == "__main__":
    main()