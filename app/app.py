"""Streamlit dashboard: promo scenarios and interactive ROI."""
from pathlib import Path

import pandas as pd
import streamlit as st

REPORTS = Path(__file__).resolve().parents[1] / "reports"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]

st.set_page_config(page_title="Rossmann promo scenarios", layout="wide")


@st.cache_data
def load():
    daily = pd.read_csv(REPORTS / "scenarios_daily.csv", parse_dates=["date"])
    uplift = pd.read_csv(REPORTS / "uplift_by_weekday.csv", index_col="weekday")
    return daily, uplift


daily, uplift = load()

st.title("Rossmann: promo scenarios, 1 Aug - 17 Sep 2015")
st.caption("Forecast for the 856 stores in test.csv, Mon-Sat, excluding 15 Aug "
           "(partial closure). Currency units are as in the dataset.")

# ---------- sidebar: assumptions ----------
st.sidebar.header("Assumptions")
scenario = st.sidebar.selectbox(
    "Promo scenario", ["base", "every_week", "no_promo"],
    help="base = actual promo calendar from test.csv; every_week = promo on "
         "all Mon-Fri; no_promo = none.")
uplift_case = st.sidebar.radio(
    "Promo uplift", ["central", "low (95% CI)", "high (95% CI)"],
    help="CI comes from the regression fit and assumes independent residuals, "
         "so it understates the real uncertainty.")
margin = st.sidebar.slider("Gross margin on extra sales (%)", 5, 40, 20) / 100
cost = st.sidebar.number_input(
    "Promo cost per store per promo day", min_value=0.0, value=300.0, step=25.0,
    help="Not in the dataset: this is your assumption.")

# ---------- uplift adjustment ----------
# The model is log-linear, so changing a weekday uplift rescales promo days only
col = {"central": "uplift_%", "low (95% CI)": "low_%", "high (95% CI)": "high_%"}[uplift_case]
ratio = (1 + uplift[col] / 100) / (1 + uplift["uplift_%"] / 100)
ratio.index = range(5)


def adjusted(d):
    f = d["dow"].map(ratio).fillna(1.0).where(d["promo"] == 1, 1.0)
    return d["total"] * f


daily = daily.assign(total_adj=daily.groupby("scenario", group_keys=False).apply(adjusted))
tot = daily.groupby("scenario")["total_adj"].sum()
sc = daily[daily["scenario"] == scenario]

promo_days = float(sc.loc[sc["promo"] == 1, "open_stores"].sum())
incr = float(tot[scenario] - tot["no_promo"])
gain = incr * margin
spend = cost * promo_days
roi = (gain - spend) / spend if spend > 0 else float("nan")
breakeven = gain / promo_days if promo_days > 0 else float("nan")

# ---------- headline numbers ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total sales", f"{tot[scenario] / 1e6:,.1f} M")
c2.metric("Incremental vs no promo", f"{incr / 1e6:,.1f} M",
          f"{incr / tot['no_promo'] * 100:+.1f}%")
c3.metric("Break-even promo cost / store-day", f"{breakeven:,.0f}" if promo_days else "n/a")
c4.metric("ROI at your cost", f"{roi * 100:,.0f}%" if spend > 0 else "n/a")

if spend > 0:
    st.write(f"With a margin of {margin:.0%} the promo adds {gain / 1e6:,.1f} M of gross "
             f"margin against {spend / 1e6:,.1f} M of promo cost "
             f"({promo_days:,.0f} promo store-days).")

# ---------- charts ----------
left, right = st.columns(2)
with left:
    st.subheader("Daily total sales by scenario")
    pivot = daily.pivot(index="date", columns="scenario", values="total_adj")
    st.line_chart(pivot / 1e6)
    st.caption("Millions. The Sunday gaps are not forecast.")
with right:
    st.subheader("Uplift of a promo day by weekday")
    u = uplift["uplift_%"].reindex(DAYS)
    u.index = [f"{i + 1} {d}" for i, d in enumerate(DAYS)]   # keeps Mon-Fri order
    st.bar_chart(u)
    st.bar_chart(uplift["uplift_%"].reindex(DAYS))
    st.dataframe(uplift.reindex(DAYS), use_container_width=True)

st.subheader("Base forecast with 80% model interval (sum of daily bounds)")
b = daily[daily["scenario"] == "base"].set_index("date")
st.line_chart(b[["total_low", "total", "total_high"]] / 1e6)
st.caption("Model uncertainty only, separate from the scenarios above. The bounds are "
           "summed per day, so this is not an 80% interval for the whole period.")

with st.expander("Limitations"):
    st.markdown("""
- Promo was not randomised, so the uplift is an association read causally.
- Every-week promo is an extrapolation: the model assumes a constant uplift per day
  and cannot see customer fatigue or pull-forward.
- Uplift CI assumes independent residuals and is a lower bound on the uncertainty.
- The final forecast cannot be validated (test.csv has no sales); the backtest
  (rolling origin, 19 folds, MAPE about 6% outside winter) is the evidence of quality.
- Margin and promo cost are assumptions, not data.
""")