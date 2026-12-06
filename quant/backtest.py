"""Turn scores into positions, then simulate trading them with costs."""
import numpy as np
import pandas as pd


def scores_to_weights(scores, mode="long_short", top_frac=0.2):
    """Decide how much of each stock to hold.

    long_short: buy the top 20%, short the bottom 20%. Market-neutral, like a quant fund.
    long_only:  buy the top 20% equally. What most people can actually do.
    Gross exposure is 1.0 (100% of capital) in both modes.
    """
    ranks = scores.rank(axis=1, pct=True)
    n_valid = scores.notna().sum(axis=1)
    longs = (ranks > 1 - top_frac).astype(float)
    shorts = (ranks <= top_frac).astype(float)
    longs = longs.div(longs.sum(axis=1).replace(0, np.nan), axis=0)
    shorts = shorts.div(shorts.sum(axis=1).replace(0, np.nan), axis=0)
    if mode == "long_only":
        w = longs
    else:
        w = 0.5 * longs - 0.5 * shorts
    w = w.fillna(0.0)
    w[n_valid < 5] = 0.0  # too few stocks with data -> sit out
    return w


def run(prices, weights, cost_bps=5, rebalance_every=1):
    """Simulate the strategy.

    weights on day t are decided after day t's close, so they earn day t+1's return.
    That one-day shift is what keeps the test honest.
    cost_bps: cost per trade, in basis points (5 bps = 0.05%) of the amount traded.
    rebalance_every: only change positions every N days (fewer trades, lower costs).
    """
    rets = prices.pct_change().fillna(0.0)
    if rebalance_every > 1:
        keep = np.arange(len(weights)) % rebalance_every == 0
        weights = weights[keep].reindex(weights.index).ffill().fillna(0.0)  # hold between rebalances

    held = weights.shift(1).fillna(0.0)  # positions we actually hold during each day
    gross = (held * rets).sum(axis=1)
    turnover = (weights - weights.shift(1)).abs().sum(axis=1).fillna(0.0)
    costs = turnover.shift(1).fillna(0.0) * cost_bps / 1e4
    net = gross - costs
    return pd.DataFrame({"gross": gross, "net": net, "turnover": turnover})


def buy_and_hold(prices):
    """Benchmark: equal money in every stock that has a price."""
    w = prices.notna().astype(float)
    w = w.div(w.sum(axis=1), axis=0)
    return run(prices, w, cost_bps=0, rebalance_every=21)
