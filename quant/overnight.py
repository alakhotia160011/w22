"""Overnight study: do thin, after-hours moves reverse once the real market opens?

Three ideas we test:
  1. Thin hours overreact. A big overnight move on low volume should snap back after the open.
  3. Volume tells you if a move is "informed". Busy overnight moves should keep going,
     quiet ones should reverse.
  4. Overnight is retail-heavy. Hype names should overreact more than boring ones.

The question for each day and stock:
  gap      = open (9:30) / previous close (16:00) - 1       -> the overnight move
  ext_vol  = volume traded between 16:00 yesterday and 9:30 today
  then: what happens from the open to midday, and from the open to the close?

We measure "follow-through" = sign(gap) * later return.
  Positive -> the move kept going.  Negative -> it reversed (good for a "fade" trade).

Run:
    python -m quant.overnight            # hourly bars incl. pre/post market, last ~2 years
    python -m quant.overnight --fake     # made-up data with a planted effect, to test the code
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

# Names that small traders pile into (our guess at "retail-heavy"). Easy to edit.
RETAIL = ["TSLA", "NVDA", "AMD", "PLTR", "GME", "AMC", "SOFI", "HOOD", "COIN", "MSTR",
          "RIVN", "LCID", "NIO", "MARA", "RIOT", "SMCI", "RDDT", "IONQ", "RKLB", "SNAP"]
# Big, boring, mostly-institutional names to compare against.
BORING = ["KO", "PEP", "PG", "JNJ", "WMT", "MRK", "XOM", "JPM", "V", "MA",
          "HD", "COST", "UNH", "MCD", "CVX", "ABT", "LIN", "VZ", "T", "SPY"]

OPEN, MIDDAY, CLOSE = "09:30", "12:00", "16:00"


# ---------- 1. Get hourly bars (including pre- and post-market) ----------

def download_bars(tickers, interval="1h", period="730d"):
    """Hourly bars with extended hours, from Yahoo. Yahoo keeps ~2 years of hourly data.

    Note: Yahoo covers pre-market (4:00-9:30) and post-market (16:00-20:00) only,
    not the 20:00-4:00 overnight session. That's fine as a first proxy.
    Returns one long table: ticker, time (New York), open, high, low, close, volume.
    """
    import yfinance as yf

    frames = []
    for t in tickers:
        df = yf.Ticker(t).history(period=period, interval=interval, prepost=True, auto_adjust=True)
        if df.empty:
            print(f"  no data for {t}")
            continue
        df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
        df.index = df.index.tz_convert("America/New_York").tz_localize(None)
        frames.append(df.rename_axis("time").reset_index().assign(ticker=t))
    bars = pd.concat(frames, ignore_index=True)
    DATA_DIR.mkdir(exist_ok=True)
    bars.to_csv(DATA_DIR / f"bars_{interval}.csv", index=False)
    return bars


def load_bars(tickers, refresh=False, interval="1h"):
    path = DATA_DIR / f"bars_{interval}.csv"
    if refresh or not path.exists():
        return download_bars(tickers, interval=interval)
    return pd.read_csv(path, parse_dates=["time"])


# ---------- 2. Turn bars into one row per stock per day ----------

def daily_table(bars):
    """For each stock and day: previous close, gap, overnight volume, and what came next.

    Only uses information known at 9:30 to describe the gap (prev close, open, ext_vol),
    and only later prices for the outcome. That keeps it honest.
    """
    b = bars.copy()
    b["date"] = b["time"].dt.normalize()
    clock = b["time"].dt.strftime("%H:%M")
    b["regular"] = (clock >= OPEN) & (clock < CLOSE)

    rows = []
    for ticker, g in b.groupby("ticker"):
        g = g.sort_values("time")
        reg = g[g["regular"]]
        days = reg.groupby("date").agg(
            open=("open", "first"),
            close=("close", "last"),
            reg_vol=("volume", "sum"),
        )
        # "Midday": close of the last regular bar that starts before 12:00.
        before_noon = reg[reg["time"].dt.strftime("%H:%M") < MIDDAY]
        days["mid"] = before_noon.groupby("date")["close"].last()

        # Extended-hours volume: everything outside regular hours, credited to the NEXT open.
        ext = g[~g["regular"]].copy()
        # Bars after the close belong to the next trading day's overnight.
        trading_days = days.index.values
        after_close = ext["time"].dt.strftime("%H:%M") >= CLOSE
        pos = np.searchsorted(trading_days, ext["date"].values, side="left")
        pos = np.where(after_close.values, np.searchsorted(trading_days, ext["date"].values, side="right"), pos)
        ok = pos < len(trading_days)
        ext = ext[ok]
        ext["for_day"] = trading_days[pos[ok]]
        days["ext_vol"] = ext.groupby("for_day")["volume"].sum()
        days["ext_vol"] = days["ext_vol"].fillna(0)

        days["prev_close"] = days["close"].shift(1)
        days["ticker"] = ticker
        rows.append(days.iloc[1:])  # first day has no previous close

    t = pd.concat(rows).reset_index()
    t["gap"] = t["open"] / t["prev_close"] - 1
    t["to_mid"] = t["mid"] / t["open"] - 1
    t["to_close"] = t["close"] / t["open"] - 1
    return add_features(t)


def add_features(t, window=20):
    """Compare each day with that stock's own recent past (past days only, no peeking)."""
    t = t.sort_values(["ticker", "date"]).copy()
    by = t.groupby("ticker")
    past = lambda s, f: by[s].transform(lambda x: getattr(x.shift(1).rolling(window, min_periods=10), f)())
    # How big is this gap compared with this stock's usual daily move?
    t["gap_z"] = t["gap"] / past("to_close", "std")
    # Is tonight busier or quieter than usual for this stock? (1.0 = average)
    t["vol_ratio"] = t["ext_vol"] / past("ext_vol", "mean")
    t["group"] = np.where(t["ticker"].isin(RETAIL), "retail", "boring")
    return t.dropna(subset=["gap_z", "vol_ratio"])


# ---------- 3. The tests ----------

def follow_through(t, by):
    """Average of sign(gap) * later return, in basis points, for each bucket.

    Negative = the gap reversed. t-stat above ~2 (in size) means it's probably not luck.
    """
    t = t.copy()
    s = np.sign(t["gap"])
    t["ft_mid"] = s * t["to_mid"] * 1e4
    t["ft_close"] = s * t["to_close"] * 1e4

    def summarize(g):
        n = len(g)
        out = {"days": n}
        for col in ("ft_mid", "ft_close"):
            m, sd = g[col].mean(), g[col].std()
            out[col.replace("ft_", "to_") + "_bps"] = m
            out[col.replace("ft_", "t_")] = m / (sd / np.sqrt(n)) if n > 1 and sd > 0 else np.nan
        return pd.Series(out)

    return t.groupby(by, observed=True).apply(summarize, include_groups=False).round(1)


def buckets(t):
    t = t.copy()
    t["gap_size"] = pd.cut(t["gap_z"].abs(), [0, 0.5, 1, 2, np.inf],
                           labels=["tiny", "small", "big", "huge"])
    t["overnight_vol"] = np.where(t["vol_ratio"] < 1, "quiet", "busy")
    return t


def fade_strategy(t, min_gap_z=1.0, cost_bps=10):
    """Trade idea: on big, QUIET overnight gaps, bet against the gap from open to close.

    cost_bps is the round-trip cost (spread + slippage). Opening prints are noisy, so be generous.
    """
    pick = t[(t["gap_z"].abs() >= min_gap_z) & (t["vol_ratio"] < 1)]
    pnl = -np.sign(pick["gap"]) * pick["to_close"] * 1e4 - cost_bps
    daily = pnl.groupby(pick["date"]).mean()  # equal-weight all trades on the same day
    return {
        "trades": len(pick),
        "avg_trade_bps": pnl.mean(),
        "win_rate": (pnl > 0).mean(),
        "daily_sharpe": daily.mean() / daily.std() * np.sqrt(252) if len(daily) > 1 else np.nan,
    }


def report(t):
    t = buckets(t)
    pd.set_option("display.width", 120)
    print(f"{t['ticker'].nunique()} stocks, {len(t)} stock-days, "
          f"{t['date'].min().date()} to {t['date'].max().date()}\n")
    print("Follow-through after the open (negative = the gap reversed)\n")
    print("Idea 1: by gap size")
    print(follow_through(t, "gap_size"), "\n")
    print("Idea 3: big gaps (|gap_z| >= 1), quiet vs busy overnight volume")
    print(follow_through(t[t["gap_z"].abs() >= 1], "overnight_vol"), "\n")
    print("Idea 4: big gaps, retail-heavy vs boring names")
    print(follow_through(t[t["gap_z"].abs() >= 1], ["group", "overnight_vol"]), "\n")
    print("Fade trade on big quiet gaps, after 10 bps costs:")
    for k, v in fade_strategy(t).items():
        print(f"  {k:14s} {v:,.2f}")


# ---------- Fake data, to check the code finds an effect when one exists ----------

def fake_bars(n_days=300, tickers=("AAA", "BBB", "TSLA", "GME"), revert=0.5, seed=0):
    """Hourly bars where quiet overnight gaps revert by `revert` (0.5 = half) during the day."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2024-01-02", periods=n_days)
    hours = ["04:00", "05:00", "06:00", "07:00", "08:00", "09:00", "09:30", "10:30",
             "11:30", "12:30", "13:30", "14:30", "15:30", "16:00", "17:00", "18:00", "19:00"]
    out = []
    for t in tickers:
        price = 100.0
        for d in days:
            busy = rng.random() < 0.5
            gap = rng.normal(0, 0.01)
            open_ = price * (1 + gap)
            drift = (0 if busy else -revert * gap) + rng.normal(0, 0.01)
            reg_path = open_ * (1 + drift * np.linspace(0, 1, 8)[1:])
            pre_vol = 50_000 if busy else 5_000
            for h in hours:
                ts = pd.Timestamp(f"{d.date()} {h}")
                if h < "09:30":
                    p, v = price + (open_ - price) * (hours.index(h) + 1) / 6, pre_vol
                elif h < "16:00":
                    i = hours.index(h) - 6
                    p, v = reg_path[i], 1_000_000
                else:
                    p, v = reg_path[-1], 20_000
                o = open_ if h == "09:30" else p
                out.append((t, ts, o, max(o, p), min(o, p), p, v))
            price = reg_path[-1]
    return pd.DataFrame(out, columns=["ticker", "time", "open", "high", "low", "close", "volume"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fake", action="store_true")
    p.add_argument("--refresh", action="store_true")
    args = p.parse_args()
    bars = fake_bars() if args.fake else load_bars(RETAIL + BORING, refresh=args.refresh)
    report(daily_table(bars))


if __name__ == "__main__":
    main()
