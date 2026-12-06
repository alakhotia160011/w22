"""Signals: each one turns prices into a score per stock per day.

Rule: the score on day t may only use prices up to and including day t's close.
The backtester then trades on day t+1, so nothing peeks at the future.

Higher score = we want to own more of it.
"""
import pandas as pd


def momentum(prices, lookback=252, skip=21):
    """12-month return, skipping the latest month. Winners keep winning (slowly)."""
    return prices.shift(skip) / prices.shift(lookback) - 1


def reversal(prices, lookback=5):
    """Short-term mean reversion: last week's losers tend to bounce. Minus sign = buy dips."""
    return -(prices / prices.shift(lookback) - 1)


def trend(prices, window=200):
    """How far price is above its 200-day average. Above = uptrend."""
    return prices / prices.rolling(window).mean() - 1


def low_vol(prices, window=60):
    """Calmer stocks have done about as well as wild ones, with less risk. Minus sign = prefer calm."""
    return -prices.pct_change().rolling(window).std()


SIGNALS = {
    "momentum": momentum,
    "reversal": reversal,
    "trend": trend,
    "low_vol": low_vol,
}


def zscore(scores):
    """Rank-free cross-sectional z-score: compare each stock to the others on the same day."""
    mean = scores.mean(axis=1)
    std = scores.std(axis=1)
    return scores.sub(mean, axis=0).div(std, axis=0).clip(-3, 3)


def combine(prices, names=None, weights=None):
    """Average many weak signals into one score. This is the Medallion idea, in miniature."""
    names = names or list(SIGNALS)
    weights = weights or {n: 1.0 for n in names}
    total = sum(weights[n] * zscore(SIGNALS[n](prices)).fillna(0) for n in names)
    # Where no signal had data yet, leave it empty rather than 0.
    any_data = sum(SIGNALS[n](prices).notna().astype(int) for n in names) > 0
    return (total / sum(weights.values())).where(any_data)
