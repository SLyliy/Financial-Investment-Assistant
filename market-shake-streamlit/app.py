import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from datetime import datetime
from stress_model import compute_market_stress
from get_fed_data import fetch_gold_last_10y_csv, get_and_save_fed_data

import os
SHOW_REFRESH = os.getenv("MARKET_SHAKE_SHOW_REFRESH", "true").lower() == "true"

st.set_page_config(page_title="MARKET SHAKE INDICATORS", layout="wide")


# button to refresh data
@st.cache_data(show_spinner=True)
def refresh_data():
    """Download / update CSV files (cached so it won't rerun on every widget change)."""
    for sid in ["SP500", "DGS10", "DGS2", "VIXCLS", "DFII10"]:
        get_and_save_fed_data(sid)
    fetch_gold_last_10y_csv("GOLD_last_10y.csv")
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = refresh_data()

# manualr refresh button
top_left, top_right = st.columns([1, 3])
with top_left:
    if SHOW_REFRESH and st.button("Refresh data"):
        refresh_data.clear()  # force new download (ignores cache)
        st.session_state.last_refresh = refresh_data()
with top_right:
    st.caption(f"Last refresh: {st.session_state.last_refresh}")


def load_csv_series(path: str, name: str) -> pd.Series:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]

    # date column
    if "date" in df.columns:
        date_col = "date"
    else:
        date_col = df.columns[0]

    # value column
    if "value" in df.columns:
        value_col = "value"
    else:
        value_col = df.columns[1]

    # parse dates (supports YYYY-MM-DD and MM/DD/YYYY)
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    # numeric values (FRED sometimes uses "." for missing)
    df[value_col] = pd.to_numeric(df[value_col], errors="coerce")

    s = (
        df[[date_col, value_col]]
        .dropna()
        .rename(columns={date_col: "date", value_col: name})
        .set_index("date")
        .sort_index()[name]
    )
    return s


def last_n_years(series: pd.Series, years: int) -> pd.Series:
    end = series.index.max()
    start = end - pd.DateOffset(years=years)
    return series.loc[series.index >= start]


def fit_line(series: pd.Series):
    s = series.dropna()
    if len(s) < 2:
        return pd.Series(index=series.index, dtype=float)

    t0 = s.index[0]
    x = (s.index - t0).days.astype(float)
    y = s.values.astype(float)

    a, b = np.polyfit(x, y, 1)
    y_fit = a * x + b
    return pd.Series(y_fit, index=s.index)


def find_inversion_intervals(df_rates: pd.DataFrame):
    inv = (df_rates["dgs2"] > df_rates["dgs10"]).astype(int)
    if inv.sum() == 0:
        return []

    intervals = []
    in_block = False
    start = None

    for date, val in inv.items():
        if val == 1 and not in_block:
            in_block = True
            start = date
        elif val == 0 and in_block:
            in_block = False
            end = date
            intervals.append((start, end))
            start = None

    if in_block and start is not None:
        intervals.append((start, df_rates.index.max()))

    return intervals


def fit_line_log(series: pd.Series):
    s = series.dropna()
    s = s[s > 0]
    if len(s) < 2:
        return pd.Series(index=series.index, dtype=float)

    y = np.log(s.values.astype(float))
    t0 = s.index[0]
    x = (s.index - t0).days.astype(float)

    a, b = np.polyfit(x, y, 1)
    y_fit = a * x + b
    return pd.Series(y_fit, index=s.index)


###### LOAD THE DATA ######################################
st.title("Market Shake Indicators Visualized")

spx_path = "SP500_last_10y.csv"
dgs2_path = "DGS2_last_10y.csv"
dgs10_path = "DGS10_last_10y.csv"
vix_path = "VIXCLS_last_10y.csv"
gold_path = "GOLD_last_10y.csv"
real_yield_path = "DFII10_last_10y.csv"

# Load series (supports both formats)
spx = load_csv_series(spx_path, "spx")
dgs2 = load_csv_series(dgs2_path, "dgs2")
dgs10 = load_csv_series(dgs10_path, "dgs10")
vix = load_csv_series(vix_path, "vix")
gold = load_csv_series(gold_path, "gold")

# Stress model (includes new gold/real yield flag)
stress = compute_market_stress(
    spx_path=spx_path,
    vix_path=vix_path,
    dgs2_path=dgs2_path,
    dgs10_path=dgs10_path,
    gold_path=gold_path,
    real_yield_path=real_yield_path,
)

st.markdown("### Classification Flags Market Stress")

st.info(
    f"""
**Shake Score:** {stress['score']} / 5  low risk

**Flags**
- Trend damage: {stress['trend']}
- Elevated VIX: {stress['vix']}
- Yield curve inversion: {stress['yield_curve']}
- Liquidity stress (corr): {stress['corr']}
- Gold vs real yields (global): {stress['gold_real']}

**Metrics**
- 10Y–2Y spread: {stress['yc_spread']}%
- Equity–rate corr: {stress['eq_rate_corr']}
"""
)

####### CHARTS ############################################

# CHART 1: SPX log trend lines
spx_10y = last_n_years(spx, 10)
spx_2y = last_n_years(spx, 2)

spx_10y_m = spx_10y.resample("ME").mean()
spx_2y_m = spx_2y.resample("ME").mean()

log_spx_10y = np.log(spx_10y_m[spx_10y_m > 0])
fit_log_10y = fit_line_log(spx_10y_m)
fit_log_2y = fit_line_log(spx_2y_m)

fig1 = go.Figure()
fig1.add_trace(go.Scatter(x=log_spx_10y.index, y=log_spx_10y.values, mode="lines", name="log(S&P 500) (10Y)"))
fig1.add_trace(go.Scatter(x=fit_log_10y.index, y=fit_log_10y.values, mode="lines", name="Best-fit (10Y) in log space"))
fig1.add_trace(go.Scatter(x=fit_log_2y.index, y=fit_log_2y.values, mode="lines", name="Best-fit (2Y) in log space"))

fig1.update_layout(
    title="S&P 500 (Log Scale): Last 10 Years + Best-Fit Trend Lines (10Y vs 2Y)",
    xaxis_title="Date",
    yaxis_title="ln(Index Level)",
    legend_title="Series",
    height=520,
)

# CHART 2: Yield curve with inversion highlighting
rates = pd.concat([dgs2, dgs10], axis=1, join="inner").dropna()
rates_m = rates.resample("ME").mean()

rates_5y = last_n_years(rates_m["dgs2"], 5).to_frame("dgs2").join(
    last_n_years(rates_m["dgs10"], 5).to_frame("dgs10"), how="inner"
).dropna()

intervals = find_inversion_intervals(rates_5y)

fig2 = go.Figure()
fig2.add_trace(go.Scatter(x=rates_5y.index, y=rates_5y["dgs10"], mode="lines", name="10Y Yield"))
fig2.add_trace(go.Scatter(x=rates_5y.index, y=rates_5y["dgs2"], mode="lines", name="2Y Yield"))

for (start, end) in intervals:
    fig2.add_vrect(
        x0=start,
        x1=end,
        fillcolor="rgba(255, 99, 71, 0.25)",
        opacity=0.65,
        layer="below",
        line_width=0,
    )

fig2.update_layout(
    title="US Treasury Yields: 2Y vs 10Y (Last 5 Years) — Inversions Highlighted (2Y > 10Y)",
    xaxis_title="Date",
    yaxis_title="Yield (%)",
    legend_title="Series",
    height=520,
)

# CHART 3: VIX monthly
vix_m = vix.resample("ME").mean()
vix_10y = last_n_years(vix_m, 10)

fig3 = go.Figure()
fig3.add_trace(go.Scatter(x=vix_10y.index, y=vix_10y.values, mode="lines", name="VIX"))
fig3.update_layout(
    title="VIX Index (Last 10 Years, Monthly Average)",
    xaxis_title="Date",
    yaxis_title="VIX Level",
    legend_title="Series",
    height=450,
)

# CHART 4: GOLD monthly
gold_m = gold.resample("ME").mean()
gold_10y = last_n_years(gold_m, 10)

fig4 = go.Figure()
fig4.add_trace(go.Scatter(x=gold_10y.index, y=gold_10y.values, mode="lines", name="Gold (USD/oz)"))
fig4.update_layout(
    title="Gold Price (Last 10 Years, Monthly Average)",
    xaxis_title="Date",
    yaxis_title="USD per oz",
    legend_title="Series",
    height=450,
)

# Layout
c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(fig1, use_container_width=True)
with c2:
    st.plotly_chart(fig2, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    st.plotly_chart(fig3, use_container_width=True)
with c4:
    st.plotly_chart(fig4, use_container_width=True)

# Notes
latest_date = rates_5y.index.max().date()
latest_spread = rates_5y["dgs10"].iloc[-1] - rates_5y["dgs2"].iloc[-1]
st.caption(
    f"Latest monthly date: {latest_date} | Yield spread (10Y-2Y): {latest_spread:.2f}% | "
    "Inversion windows shown as shaded bands."
)
