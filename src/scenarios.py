"""Promo scenarios and break-even ROI, kept separate from model uncertainty."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from src.prepare import build_series
from src.models import sarimax_interval
from src.forecast import FINAL, PARTIAL_OPEN_SHARE, load_future, store_scale

MARGINS = (0.10, 0.20, 0.30)   # gross margin grid: an assumption, not in the data


def calendar(fut, name):
    """Promo calendar for a scenario (Saturday never had a promo in history)."""
    f = fut.copy()
    if name == "no_promo":
        f["promo"] = 0
    elif name == "every_week":
        f["promo"] = (f["dow"] < 5).astype(int)
    return f


def main():
    df = build_series()
    fut, store_ids = load_future()
    fut = fut.asfreq("D")
    scale = store_scale(store_ids)

    daily, rows = [], []
    for name in ("base", "no_promo", "every_week"):
        f = calendar(fut, name)
        pred, lo, hi = sarimax_interval(df, f, **FINAL)
        d = f.assign(pred=pred * scale, lo=lo * scale, hi=hi * scale)
        # Same day set as the base forecast: Mon-Sat, no partial closure
        d = d[(d["dow"] < 6) & (d["open_share"] >= PARTIAL_OPEN_SHARE)].copy()
        d["scenario"] = name
        d["total"] = d["pred"] * d["open_stores"]
        d["total_low"] = d["lo"] * d["open_stores"]
        d["total_high"] = d["hi"] * d["open_stores"]
        daily.append(d)
        rows.append({"scenario": name,
                     "promo_store_days": float(d.loc[d["promo"] == 1, "open_stores"].sum()),
                     "total_sales": d["total"].sum()})

    summ = pd.DataFrame(rows).set_index("scenario")
    summ["incremental_revenue"] = summ["total_sales"] - summ.loc["no_promo", "total_sales"]
    summ["uplift_%"] = summ["incremental_revenue"] / summ.loc["no_promo", "total_sales"] * 100

    # Break-even promo cost per promo store-day = incremental gross margin / promo store-days
    for m in MARGINS:
        summ[f"breakeven_cost_m{int(m * 100)}"] = (
            summ["incremental_revenue"] * m / summ["promo_store_days"])

    pd.concat(daily).to_csv(ROOT / "reports" / "scenarios_daily.csv", index_label="date")
    summ.to_csv(ROOT / "reports" / "scenarios_summary.csv")
    pd.options.display.float_format = "{:,.1f}".format
    print(summ.T)


if __name__ == "__main__":
    main()