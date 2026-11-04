"""SARIMAX models with exogenous regressors for the rolling-origin backtest."""
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX


def xmas_ramp(index):
    """Linear ramp over Dec 1-23 (0 -> 1), zero on all other days."""
    ramp = np.where((index.month == 12) & (index.day <= 23), index.day / 23.0, 0.0)
    return pd.Series(ramp, index=index)


def make_features(df, kind):
    """Exogenous matrix for history and future days (must contain no NaN)."""
    X = pd.DataFrame(index=df.index)
    # Mon-Sat dummies replace the intercept (Sunday is never modelled)
    for d in range(6):
        X[f"dow{d}"] = (df["dow"] == d).astype(float)
    if kind == "promo":
        X["promo"] = df["promo"].astype(float)
    else:
        # Promo only runs Mon-Fri, so one promo column per weekday
        for d in range(5):
            X[f"promo_dow{d}"] = ((df["promo"] == 1) & (df["dow"] == d)).astype(float)
     # Christmas ramp and school holidays can be switched on separately
    if kind in ("full", "xmas"):
        X["xmas_ramp"] = xmas_ramp(df.index)
    if kind in ("full", "school"):
        X["school_share"] = df["school_share"]
    return X


def sarimax_forecast(train, test, kind="promo", order=(1, 0, 1)):
    """Fit on train (log target) and forecast len(test) days, back-transformed."""
    X = make_features(pd.concat([train, test]), kind)
    y = np.log(train["y"])  # NaN days stay NaN, the Kalman filter skips them
    model = SARIMAX(y, exog=X.loc[train.index], order=order, trend="n",
                    enforce_stationarity=False, enforce_invertibility=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = model.fit(disp=False, maxiter=200)
    fc = res.get_forecast(steps=len(test), exog=X.loc[test.index])
    return np.exp(fc.predicted_mean.to_numpy())

def sarimax_interval(train, test, kind="promo_dow", order=(1, 0, 1), alpha=0.2):
    """Like sarimax_forecast, but also returns the (1 - alpha) prediction interval.
    Returns (pred, lower, upper), all back-transformed from log."""
    X = make_features(pd.concat([train, test]), kind)
    y = np.log(train["y"])
    model = SARIMAX(y, exog=X.loc[train.index], order=order, trend="n",
                    enforce_stationarity=False, enforce_invertibility=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = model.fit(disp=False, maxiter=200)
    fc = res.get_forecast(steps=len(test), exog=X.loc[test.index])
    ci = fc.conf_int(alpha=alpha)
    return (np.exp(fc.predicted_mean.to_numpy()),
            np.exp(ci.iloc[:, 0].to_numpy()),
            np.exp(ci.iloc[:, 1].to_numpy()))