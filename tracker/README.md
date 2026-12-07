# Portfolio tracker

A small Python script that shows how your portfolio is doing. It is a learning project, so the code is short and has lots of comments.

## What it shows

For each holding:

- **Value**: shares × today's price
- **Gain $ / Gain %**: value minus what you paid
- **Weight**: how much of your whole portfolio this holding is

Plus a total line, and an optional pie chart.

## How to run it

```bash
cd tracker
pip install -r requirements.txt   # one time only: installs yfinance and matplotlib
python tracker.py                 # runs on the sample file
```

Example output:

```
Ticker      Shares       Price         Value       Gain $   Gain %   Weight
---------------------------------------------------------------------------
VOO          10.00      620.00      6,200.00    +1,400.00   +29.2%    35.3%
MSFT          8.00      440.00      3,520.00      +240.00    +7.3%    20.0%
...
TOTAL                              17,571.00    +1,763.50   +11.2%   100.0%
```

## Use your own holdings

1. Copy `sample_portfolio.csv` to `my_portfolio.csv`.
2. Put in your own rows:
   - `account` (optional): a label like `Roth`, so the same ticker in two accounts shows twice
   - `ticker`: like `AAPL`
   - `shares`: how many you own
   - `avg_cost`: what you paid per share, on average
   - `price` (optional): today's price. Leave it out or blank and the script asks Yahoo Finance.
3. Run `python tracker.py my_portfolio.csv`
4. Add `--chart` to also save `allocation.png`.

`my_portfolio.csv` and `allocation.png` are in `.gitignore`, so your real numbers never get pushed to GitHub.

## Where prices come from

The easy way: ask Claude (with the Robinhood connector on) to "refresh my portfolio CSV". Claude reads your positions and prices from Robinhood and writes `my_portfolio.csv` with all four columns. Then you run the script.

Why not call Robinhood straight from Python? The connector lives inside Claude, so a script on your computer can't reach it. Claude does the fetching, the script does the math.

If a row has no `price`, the script falls back to Yahoo Finance.

## How the code works

`tracker.py` has five small steps, each in its own function:

| Step | Function | What it does |
|------|----------|--------------|
| 1 | `load_positions` | Reads the CSV into a list of dicts |
| 2 | `get_prices` | Asks Yahoo Finance for prices the CSV doesn't have |
| 3 | `build_report` | Does the math: value, gain, weight |
| 4 | `print_report` | Prints the table |
| 5 | `save_chart` | Draws a pie chart (only with `--chart`) |

`main()` at the bottom calls them in order.

## Python ideas you'll see

- **list**: an ordered group, `[1, 2, 3]`
- **dict**: labelled values, `{"ticker": "AAPL", "shares": 15}`
- **function** (`def`): a named block of code you can reuse
- **for loop**: do something for each item in a list
- **f-string**: `f"Price: {price:.2f}"` puts values into text
- **try / except**: try something, and handle it if it fails

## Ideas to try next

- Add a "day change" column (hint: look at the second-to-last row in `get_prices`).
- Group holdings by account (add an `account` column to the CSV).
- Sort by gain instead of by value.
