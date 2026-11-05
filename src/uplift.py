"""Promo uplift by weekday with 95% confidence intervals (final regression)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from src.prepare import build_series
from src.models import make_features


def main():
    df = build_series()
    X = make_features(df, "xmas")
    y = np.log(df["y"])
    res = SARIMAX(y, exog=X, order=(0, 0, 0), trend="n").fit(disp=False)

    names = [f"promo_dow{d}" for d in range(5)]
    ci = res.conf_int().loc[names]
    tab = pd.DataFrame({"uplift_%": (np.exp(res.params[names]) - 1) * 100,
                        "low_%": (np.exp(ci[0]) - 1) * 100,
                        "high_%": (np.exp(ci[1]) - 1) * 100}).round(1)
    tab.index = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    print(tab)
    tab.to_csv(ROOT / "reports" / "uplift_by_weekday.csv", index_label="weekday")


if __name__ == "__main__":
    main()