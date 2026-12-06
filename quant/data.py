"""Get daily prices.

Real data comes from Yahoo Finance (yfinance) and is saved to quant/data/prices.csv
so you only download once. Fake data (random walks) is for testing the code.
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
PRICES_CSV = DATA_DIR / "prices.csv"

# A mix of liquid ETFs and big US stocks. Easy to change.
UNIVERSE = [
    # Broad market and sector ETFs
    "SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP",
    "XLI", "XLU", "XLB", "XLRE", "XLC",
    # Bonds, gold, international
    "TLT", "IEF", "GLD", "EFA", "EEM",
    # Large-cap stocks
    "AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "JPM", "JNJ", "XOM", "PG",
    "KO", "PEP", "WMT", "HD", "UNH", "V", "MA", "COST", "CVX", "MRK",
]


def download(tickers=UNIVERSE, start="2010-01-01"):
    """Download adjusted close prices and save them to a CSV."""
    import yfinance as yf

    df = yf.download(tickers, start=start, auto_adjust=True, progress=False)["Close"]
    df = df.dropna(how="all")  # drop days where nothing traded
    DATA_DIR.mkdir(exist_ok=True)
    df.to_csv(PRICES_CSV)
    print(f"Saved {df.shape[1]} tickers x {df.shape[0]} days to {PRICES_CSV}")
    return df


def load_prices(refresh=False):
    """Load prices from the CSV, downloading first if needed."""
    if refresh or not PRICES_CSV.exists():
        return download()
    return pd.read_csv(PRICES_CSV, index_col=0, parse_dates=True)


def fake_prices(n_tickers=30, n_days=2500, seed=0):
    """Random-walk prices with NO real pattern in them.

    Any strategy that looks good on this data is a bug (usually look-ahead).
    """
    rng = np.random.default_rng(seed)
    rets = rng.normal(0.0003, 0.015, size=(n_days, n_tickers))
    dates = pd.bdate_range("2015-01-01", periods=n_days)
    cols = [f"T{i:02d}" for i in range(n_tickers)]
    return pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=dates, columns=cols)
