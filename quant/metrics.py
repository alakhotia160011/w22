"""Scorecard numbers for a daily return series."""
import numpy as np
import pandas as pd

DAYS = 252  # trading days in a year


def stats(daily, turnover=None):
    daily = daily.dropna()
    started = daily.ne(0).cumsum() > 0  # skip the warm-up days before the first trade
    daily = daily[started]
    if turnover is not None:
        turnover = turnover[started]
    equity = (1 + daily).cumprod()
    years = len(daily) / DAYS
    cagr = equity.iloc[-1] ** (1 / years) - 1 if years > 0 else np.nan
    vol = daily.std() * np.sqrt(DAYS)
    sharpe = daily.mean() / daily.std() * np.sqrt(DAYS) if daily.std() > 0 else np.nan
    drawdown = equity / equity.cummax() - 1
    out = {
        "CAGR": cagr,                       # average yearly growth
        "Vol": vol,                         # how bumpy, per year
        "Sharpe": sharpe,                   # return per unit of bumpiness (1+ is good)
        "MaxDD": drawdown.min(),            # worst fall from a peak
        "HitRate": (daily > 0).mean(),      # share of up days
    }
    if turnover is not None:
        out["Turnover/yr"] = turnover.mean() * DAYS  # how many times we trade the book per year
    return out


def table(results):
    """results: {name: dict from stats()} -> neat DataFrame."""
    df = pd.DataFrame(results).T
    fmt = {"CAGR": "{:.1%}", "Vol": "{:.1%}", "Sharpe": "{:.2f}", "MaxDD": "{:.1%}",
           "HitRate": "{:.1%}", "Turnover/yr": "{:.0f}x"}
    return df.apply(lambda col: col.map(lambda v: fmt.get(col.name, "{}").format(v)))
