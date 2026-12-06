"""Run every signal, plus the combined score, and print a scorecard.

    python -m quant.run              # real data (downloads on first run)
    python -m quant.run --fake       # random-walk data, to check the code is honest
    python -m quant.run --mode long_only --cost 10
"""
import argparse
from pathlib import Path

import pandas as pd

from . import backtest, data, metrics, signals

OUT_DIR = Path(__file__).parent / "output"


def evaluate(prices, mode, cost_bps, rebalance_every, split_date):
    """Backtest each signal and the combo. Report the old period and the newer, held-out period."""
    scores = {name: fn(prices) for name, fn in signals.SIGNALS.items()}
    scores["COMBINED"] = signals.combine(prices)

    curves, tables = {}, {"before": {}, "after": {}}
    for name, sc in scores.items():
        w = backtest.scores_to_weights(sc, mode=mode)
        res = backtest.run(prices, w, cost_bps=cost_bps, rebalance_every=rebalance_every)
        curves[name] = res["net"]
        for part, mask in (("before", res.index < split_date), ("after", res.index >= split_date)):
            tables[part][name] = metrics.stats(res["net"][mask], res["turnover"][mask])

    bh = backtest.buy_and_hold(prices)
    curves["buy_and_hold"] = bh["net"]
    for part, mask in (("before", bh.index < split_date), ("after", bh.index >= split_date)):
        tables[part]["buy_and_hold"] = metrics.stats(bh["net"][mask], bh["turnover"][mask])
    return curves, tables


def plot(curves, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 5))
    for name, daily in curves.items():
        lw = 2.5 if name in ("COMBINED", "buy_and_hold") else 1
        ax.plot((1 + daily).cumprod(), label=name, lw=lw)
    ax.set_yscale("log")
    ax.set_title("Growth of $1 (after costs, log scale)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    print(f"Chart saved to {path}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fake", action="store_true", help="use random-walk data")
    p.add_argument("--refresh", action="store_true", help="re-download prices")
    p.add_argument("--mode", default="long_short", choices=["long_short", "long_only"])
    p.add_argument("--cost", type=float, default=5, help="trading cost in bps per trade")
    p.add_argument("--rebalance", type=int, default=5, help="trade every N days")
    p.add_argument("--split", default="2020-01-01", help="start of held-out test period")
    args = p.parse_args()

    prices = data.fake_prices() if args.fake else data.load_prices(refresh=args.refresh)
    print(f"{prices.shape[1]} tickers, {prices.index[0].date()} to {prices.index[-1].date()}")
    print(f"mode={args.mode}  cost={args.cost}bps  rebalance every {args.rebalance} days\n")

    curves, tables = evaluate(prices, args.mode, args.cost, args.rebalance, pd.Timestamp(args.split))
    pd.set_option("display.width", 120)
    print(f"=== Before {args.split} (where you'd develop ideas) ===")
    print(metrics.table(tables["before"]), "\n")
    print(f"=== From {args.split} on (the honest test) ===")
    print(metrics.table(tables["after"]), "\n")

    OUT_DIR.mkdir(exist_ok=True)
    plot(curves, OUT_DIR / ("equity_fake.png" if args.fake else "equity.png"))


if __name__ == "__main__":
    main()
