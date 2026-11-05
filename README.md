# Rossmann Sales Forecasting: scenarios and promo ROI

Daily sales forecast for the Rossmann drugstore chain with base / upside / downside
views, a promo scenario analysis, and an interactive ROI dashboard. Built end to end:
raw CSV → SQLite → EDA → backtested models → forecast → dashboard.

**Question answered:** how much will the chain sell between 1 Aug and 17 Sep 2015, how
uncertain is that number, and what would different promo calendars add in revenue?

![Dashboard](reports/figures/rossmann_dashboard.png)

## Key results

| | |
|---|---|
| Forecast error (rolling-origin backtest, 48-day horizon, 19 folds) | **MAPE 6.2%** (5.9% outside the Christmas season, 6.9% inside) |
| Best seasonal naive baseline | MAPE 19.4% |
| 80% prediction interval, observed coverage in backtest | 86% (nominal 80%, slightly conservative) |
| Base forecast, 856 stores, Mon-Sat, 40 days | 232.5 M |
| Incremental revenue of the actual promo calendar vs no promo | +37.1 M (+19.0%) |

Promo uplift per promo day, by weekday (95% CI from the regression fit):

| Mon | Tue | Wed | Thu | Fri |
|---|---|---|---|---|
| +60.7% (55.2 to 66.5) | +45.7% (41.1 to 50.4) | +36.3% (31.9 to 40.8) | +31.4% (26.3 to 36.7) | +21.8% (18.1 to 25.6) |

Scenarios (same model, only the promo calendar changes):

| Scenario | Total sales | Incremental vs no promo |
|---|---|---|
| no_promo | 195.4 M | 0 |
| base (actual calendar from `test.csv`) | 232.5 M | +37.1 M (+19.0%) |
| every_week (promo on all Mon-Fri) | 261.2 M | +65.9 M (+33.7%), extrapolation, see limitations |

The dataset has no promo costs, so ROI is **not** invented. The break-even cost per
store per promo day is 228 / 457 / 686 currency units at a gross margin of 10 / 20 / 30%.
In the dashboard, margin and promo cost are inputs.

## What I found in the data

- **Promo is chain-wide and runs in alternating weeks** (Mon-Fri on, then off), with 13
  phase breaks in about 134 weeks. Within a week it is all-or-nothing, and the future
  calendar is known in advance (`test.csv`), so promo is a valid regressor.
- **The naive promo uplift (+26%) is confounded by weekday.** Controlling for weekday
  gives +23% (Fri) to +57% (Mon). A regression with promo × weekday reproduces this
  (+22% to +61%).
- **Total sales mix demand with opening hours.** Sundays, national holidays and regional
  holidays close most stores, so I model sales *per open store* and exclude days with
  fewer than 500 open stores or less than 95% of stores open (772 of 942 days remain).
- **180 stores have no records between 2014-07-01 and 2014-12-31** (reason not stated in
  the dataset). Their H1 2014 sales per store are about 4% lower, and the effect on the
  chain average is about 0.7%, so all stores are kept. A balanced-panel re-run
  (935 stores with full history) gives MAPE 6.26% vs 6.15% and the same coverage.
- **Only 7 holiday-flagged days remain in the target series**, too few to estimate a
  holiday effect. A Christmas ramp (Dec 1-23) is used instead. School holidays did not
  improve the backtest and were dropped.

## Method

1. **Data layer:** `train.csv` and `store.csv` are loaded into SQLite with a schema,
   a primary key on `(store_id, date)`, an index on `date`, and views for the clean
   daily series (`src/load_db.py`).
2. **Target:** daily sales per open store, chain level, log-transformed.
3. **Backtest:** expanding-window rolling origin, 365 initial training days, forecast
   origin moved by 28 days, 48-day horizon (the same as the real forecast). MAPE is
   computed on modelled days only.
4. **Models compared** (mean MAPE over 19 folds):

| Model | Mean MAPE | Median |
|---|---|---|
| Seasonal naive, lag 7 | 21.4% | 19.5% |
| Seasonal naive, lag 14 | 19.4% | 18.9% |
| Regression + ARMA(1,1) errors, promo flag + weekday | 8.1% | 7.8% |
| Regression + ARMA(1,1), promo × weekday | 7.0% | 6.1% |
| Regression, promo × weekday (no ARMA) | 6.8% | 6.0% |
| Regression + ARMA(1,1), promo × weekday + Christmas ramp | 6.7% | 6.5% |
| **Regression, promo × weekday + Christmas ramp (final)** | **6.2%** | **6.0%** |

   Main takeaways: the gain over the baselines comes from the promo calendar and weekday
   effects, not from the time-series structure (ARMA terms added nothing). The Christmas
   ramp cut winter-fold error from 10.6% to 6.9%.
5. **Final forecast:** the model is trained on all history and forecasts the 48 days in
   `test.csv`, using its promo calendar. The 856 stores in `test.csv` sell 1.2% less per
   store than the full chain, so predictions are scaled by 0.9876. The chain total is the
   per-store forecast times the open stores in `test.csv` (Mon-Sat; Sundays are not
   forecast; 15 Aug is a partial closure and is excluded from totals).
6. **Uncertainty and scenarios are kept separate:** the 80% interval is model
   uncertainty; the promo scenarios are decisions.

Technically the model is a regression with weekday dummies (statsmodels `SARIMAX` with
no ARMA terms), not a seasonal ARIMA.

## Limitations

- **The final forecast cannot be validated:** `test.csv` has no sales. The backtest is
  the evidence of quality, and it uses the actual promo calendar (known in advance).
- **Model selection used the same 19 folds** for about eight variants, so 6.2% is
  slightly optimistic. The Christmas ramp came from a diagnostic, not a blind search,
  but only 4 folds touch the winter season.
- **Promo was not randomised.** The uplift is an association read causally. The 95% CIs
  assume independent residuals and understate the real uncertainty.
- **The every_week scenario is an extrapolation.** The model assumes a constant uplift
  per promo day and cannot see customer fatigue or pull-forward. Treat it as an upper
  bound, not a recommendation.
- **ROI depends on assumptions** (margin, promo cost) that are not in the data.
- **Chain totals cover 856 stores and Mon-Sat only.** The sum of daily bounds
  (206.6 M to 261.7 M) is not an 80% interval for the total.
- **No trend term:** Jan-Jul 2015 per-store sales were about 2% above 2014, so the
  forecast may be slightly low.
- Store 622 has 11 missing `Open` values in `test.csv` (assumed open).

## Reproduce

Data is not included (Kaggle terms). Accept the rules at
https://www.kaggle.com/competitions/rossmann-store-sales, then:

```bash
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash; Linux/Mac: .venv/bin/activate
pip install -r requirements.txt

kaggle competitions download -c rossmann-store-sales -p data/raw/
python -m zipfile -e data/raw/rossmann-store-sales.zip data/raw/

python src/load_db.py        # CSV -> SQLite (db/rossmann.db)
python src/forecast.py       # reports/forecast_base.csv
python src/scenarios.py      # reports/scenarios_*.csv
python src/uplift.py         # reports/uplift_by_weekday.csv
streamlit run app/app.py     # dashboard
```

The dashboard only reads the CSV files in `reports/`, so it runs without the raw data.
Notebooks: `01_eda.ipynb` (EDA, data quality) and `02_backtest.ipynb` (backtest,
model comparison, robustness check).

## Structure

```
app/            Streamlit dashboard
notebooks/      EDA and backtesting
src/            load_db, prepare, backtest, models, forecast, scenarios, uplift
reports/        data_notes.md, result CSVs, figures
```

Details of every data-quality decision are in `reports/data_notes.md`.