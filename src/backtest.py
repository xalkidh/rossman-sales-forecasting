"""Rolling-origin backtesting and seasonal naive baselines."""
import numpy as np
import pandas as pd

HORIZON = 48          # same as the real forecast (test.csv covers 48 days)
INITIAL_TRAIN_DAYS = 365
STEP = 28             # days between forecast origins


def mape(actual, pred):
    """Mean absolute percentage error, in %."""
    actual = np.asarray(actual, dtype=float)
    pred = np.asarray(pred, dtype=float)
    return float(np.mean(np.abs((actual - pred) / actual)) * 100)


def seasonal_naive(train, test, lag):
    """Repeat the value from the same phase of the cycle, `lag` days apart."""
    y = train["y"]
    last = y.index[-1]
    first = y.index[0]
    out = []
    for t in test.index:
        # Most recent date before the origin with the same phase as t
        k = int(np.ceil((t - last).days / lag))
        src = t - pd.Timedelta(days=k * lag)
        # If that day was excluded (NaN), step back one more cycle
        while np.isnan(y.get(src, np.nan)) and src > first:
            src -= pd.Timedelta(days=lag)
        out.append(y.get(src, np.nan))
    return np.array(out, dtype=float)


def rolling_origin(df, forecast_fn, horizon=HORIZON,
                   initial=INITIAL_TRAIN_DAYS, step=STEP):
    """Expanding-window backtest. forecast_fn(train, test) -> array of len(test)."""
    rows = []
    pos = initial - 1                      # position of the last training day
    while pos + horizon < len(df):
        train = df.iloc[:pos + 1]
        test = df.iloc[pos + 1:pos + 1 + horizon]
        pred = np.asarray(forecast_fn(train, test), dtype=float)

        # Score only days that belong to the modelled series
        mask = test["y"].notna().to_numpy()
        if np.isnan(pred[mask]).any():
            raise ValueError(f"NaN forecast at origin {train.index[-1].date()}")
        rows.append({"origin": train.index[-1],
                     "mape": mape(test["y"].to_numpy()[mask], pred[mask]),
                     "n_days": int(mask.sum())})
        pos += step
    return pd.DataFrame(rows)