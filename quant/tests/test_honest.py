"""Checks that the backtest can't see the future. Run: python -m pytest quant/tests"""
import numpy as np

from quant import backtest, data, metrics, signals


def test_no_lookahead():
    """Changing tomorrow's prices must not change today's scores."""
    prices = data.fake_prices(n_tickers=10, n_days=400)
    cut = 300
    changed = prices.copy()
    changed.iloc[cut + 1:] *= np.random.default_rng(1).uniform(0.5, 2, size=changed.iloc[cut + 1:].shape)
    a = signals.combine(prices).iloc[: cut + 1]
    b = signals.combine(changed).iloc[: cut + 1]
    assert np.allclose(a.fillna(0), b.fillna(0))


def test_random_data_has_no_edge():
    """On pure noise, no strategy should earn a big Sharpe. A big one means a bug."""
    for seed in range(3):
        prices = data.fake_prices(seed=seed)
        w = backtest.scores_to_weights(signals.combine(prices))
        res = backtest.run(prices, w, cost_bps=0)
        assert abs(metrics.stats(res["net"])["Sharpe"]) < 0.8


def test_costs_reduce_returns():
    prices = data.fake_prices(n_tickers=10, n_days=500)
    w = backtest.scores_to_weights(signals.reversal(prices))
    free = backtest.run(prices, w, cost_bps=0)["net"].sum()
    paid = backtest.run(prices, w, cost_bps=10)["net"].sum()
    assert paid < free
