import pandas as pd


def compute_market_stress(
    spx_path="SP500_last_10y.csv",
    vix_path="VIXCLS_last_10y.csv",
    dgs2_path="DGS2_last_10y.csv",
    dgs10_path="DGS10_last_10y.csv",
    gold_path="GOLD_last_10y.csv",          #"Date","Value" file
    real_yield_path="DFII10_last_10y.csv",  # edited to  FRED-style file with date,value
):
    def load_series(path: str, name: str) -> pd.Series:
        """
        Loads a CSV in either format:
          1) FRED: realtime_start,realtime_end,date,value
          2) Simple: Date,Value
        Returns a sorted Series indexed by datetime with the given `name`.
        """
        df = pd.read_csv(path)

        # (strip spaces, lowercase)
        df.columns = [c.strip().lower() for c in df.columns]

        if "date" in df.columns:
            date_col = "date"
        elif "date" not in df.columns and "Date".lower() in df.columns:
            date_col = "date"
        elif "date" not in df.columns and "date" not in df.columns:
            # Fall back: assume first column is date
            date_col = df.columns[0]

        if "value" in df.columns:
            value_col = "value"
        else:
            # Fall back: assume second column is value
            value_col = df.columns[1]

        # Parse dates
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

        # FRED uses "." for missing
        df[value_col] = pd.to_numeric(df[value_col], errors="coerce")

        # Keep only date/value
        s = df[[date_col, value_col]].dropna().rename(columns={date_col: "date", value_col: name})
        return s.set_index("date").sort_index()[name]

    # load data
    spx       = load_series(spx_path, "spx")
    vix       = load_series(vix_path, "vix")
    dgs2      = load_series(dgs2_path, "dgs2")
    dgs10     = load_series(dgs10_path, "dgs10")
    gold      = load_series(gold_path, "gold")
    real_yld  = load_series(real_yield_path, "real_yield")

    daily = pd.concat([spx, vix, dgs2, dgs10, gold, real_yld], axis=1).dropna()

    # convert to monthly !!!!!!!! otherwise macro graph look too jittery
    m = daily.resample("ME").mean()

    # flags
    m["spx_ma_24"] = m["spx"].rolling(24).mean()
    m["flag_trend"] = (m["spx"] < m["spx_ma_24"]).astype(int)

    vix_mean = m["vix"].mean()
    vix_std  = m["vix"].std()
    m["flag_vix"] = (m["vix"] > (vix_mean + vix_std)).astype(int)

    m["yc_spread"] = m["dgs10"] - m["dgs2"]
    m["flag_yc"] = (m["yc_spread"] < 0).astype(int)

    m["spx_ret"] = m["spx"].pct_change()
    m["rate_chg"] = m["dgs10"].diff()
    m["eq_rate_corr"] = m["spx_ret"].rolling(12).corr(m["rate_chg"])
    m["flag_corr"] = (m["eq_rate_corr"] > 0).astype(int)

    m["gold_ma_36"] = m["gold"].rolling(36).mean()
    m["real_yield_ma_36"] = m["real_yield"].rolling(36).mean()

    m["flag_gold_real"] = (
        (m["gold"] > m["gold_ma_36"]) &
        (m["real_yield"] < m["real_yield_ma_36"])
    ).astype(int)

    m["shake_score"] = (
        m["flag_trend"] +
        m["flag_vix"] +
        m["flag_yc"] +
        m["flag_corr"] +
        m["flag_gold_real"]
    )

    latest = m.dropna().iloc[-1]

    return {
        "date": latest.name.date(),
        "score": int(latest["shake_score"]),
        "trend": int(latest["flag_trend"]),
        "vix": int(latest["flag_vix"]),
        "yield_curve": int(latest["flag_yc"]),
        "corr": int(latest["flag_corr"]),
        "gold_real": int(latest["flag_gold_real"]),
        "yc_spread": round(float(latest["yc_spread"]), 2),
        "eq_rate_corr": round(float(latest["eq_rate_corr"]), 2),
        "gold": round(float(latest["gold"]), 2),
        "real_yield": round(float(latest["real_yield"]), 2),
    }
