# quant/ — a tiny Medallion-style research kit

**The idea:** RenTech's Medallion fund doesn't rely on one great signal. It combines
thousands of weak ones, each right only a bit more than half the time, and trades
them cheaply and often. This folder does the same thing in miniature, with 4 signals
on daily prices, so you can learn the workflow.

## Run it

```bash
pip install -r quant/requirements.txt
python -m quant.run --fake          # random data: checks the code is honest
python -m quant.run                 # real data (downloads ~40 tickers since 2010)
python -m quant.run --mode long_only --cost 10
python -m pytest quant/tests        # look-ahead and sanity tests
```

Run commands from the repo root. A chart is saved to `quant/output/equity.png`.

## The pieces

| File | What it does |
|---|---|
| `data.py` | Downloads daily prices from Yahoo and saves them to a CSV. Also makes fake random prices. |
| `signals.py` | Turns prices into a score per stock per day. Higher score = want to own more. |
| `backtest.py` | Turns scores into positions and simulates trading, with costs. |
| `metrics.py` | Sharpe, CAGR, max drawdown, hit rate, turnover. |
| `run.py` | Runs everything and prints a scorecard. |

## The signals

- **momentum**: last 12 months' return, skipping the latest month. Winners tend to keep winning.
- **reversal**: last week's losers tend to bounce back a little.
- **trend**: how far price is above its 200-day average.
- **low_vol**: calm stocks tend to do about as well as wild ones, with less risk.
- **COMBINED**: each signal is turned into a z-score (how it compares with the others
  that day), then they're averaged. This is the "many weak signals" idea.

## How it stays honest

1. **No peeking.** A score on day t only uses prices up to day t's close. We trade on day t+1.
   `tests/test_honest.py` changes future prices and checks today's scores don't move.
2. **Costs.** Every trade pays `--cost` basis points (default 5 = 0.05%).
3. **Held-out period.** Results are split into "before 2020" (where you play with ideas)
   and "2020 on" (the real test). Only trust the second table. If you keep tweaking until
   the second table looks good, it stops being a real test.
4. **Fake-data check.** On random prices no strategy should look good. If one does, it's a bug.

## Modes

- `long_short` (default): buy the top 20%, short the bottom 20%. Market-neutral, like a quant fund.
  It removes the market's ups and downs, so returns are small but should be steady.
- `long_only`: just buy the top 20%. What you can do in a normal account. Compare it with `buy_and_hold`.

## Being realistic

Medallion has ~300 PhDs, tick-level data going back decades, very cheap trading, and
huge leverage. It holds trades for hours to days. We have free daily prices and 40 tickers.
So:

- Don't expect Medallion-like results. A Sharpe of 0.5 to 1 after costs on daily data is good.
- The famous signals here are well known, so a lot of their edge is gone.
- Free Yahoo data has survivorship bias: today's big stocks are the ones that did well.
  This flatters momentum and buy-and-hold.
- This is research only. Nothing here places trades.

## Overnight study (`overnight.py`)

Stocks now trade almost 24 hours, but the overnight hours are thin and full of small
traders. This study asks: **do overnight moves reverse once the real market opens?**

```bash
python -m quant.overnight --fake   # made-up data with a planted effect (checks the code)
python -m quant.overnight          # real hourly bars from Yahoo, last ~2 years
```

For each stock and day it measures the **gap** (9:30 open vs yesterday's 4 PM close) and the
**extended-hours volume** (4 PM yesterday to 9:30 today). Then it checks what happens from the
open to midday and to the close. "Follow-through" is positive if the move kept going and
negative if it reversed.

It tests three ideas:
1. **Big gaps reverse.** Results grouped by gap size (compared with the stock's normal daily move).
2. **Quiet gaps reverse, busy gaps stick.** Big gaps split by whether overnight volume was
   below or above that stock's 20-day average.
3. **Hype names overreact more.** Same split, for retail-heavy names (TSLA, GME, PLTR...) vs boring ones (KO, PG, JNJ...).

It ends with a simple **fade trade**: on big, quiet gaps, bet against the gap from open to close, paying 10 bps.

How to read it: a `t_close` below about -2 means a real-looking reversal. Between -2 and 2 is probably luck.

Limits: Yahoo's hourly data only goes back ~2 years and covers 4 AM to 8 PM, not the 8 PM to
4 AM overnight session. Robinhood has true 24-hour bars, but only through the chat connector
for now, which can't pull years of data at once. Trading exactly at the open is also hard: real
fills are worse, so be careful with small edges.

## Good next steps

1. **Pairs trading** (e.g. KO/PEP, XOM/CVX): bet that two linked prices drift back together.
2. **Weight signals by past performance** instead of equally, using only past data.
3. **Volatility targeting**: size up when markets are calm, down when wild.
4. **A bigger universe** (e.g. S&P 500) to have more bets, which is where combining pays off.
5. **Walk-forward testing**: re-fit every year, test on the next year, repeat.
