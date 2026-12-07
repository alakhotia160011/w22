"""
A small portfolio tracker.

What it does:
  1. Reads your positions from a CSV file (ticker, shares, avg_cost).
  2. Gets today's price for each ticker. If the CSV has a "price" column
     (Claude fills it from your Robinhood account), it uses that.
     If not, it asks Yahoo Finance.
  3. Prints a table: value, gain/loss, and how big each holding is.
  4. Optionally draws a pie chart of your allocation.

How to run it (from the tracker folder):
  python tracker.py                         # uses sample_portfolio.csv
  python tracker.py my_portfolio.csv        # uses your own file
  python tracker.py my_portfolio.csv --chart  # also saves a pie chart
"""

# "import" brings in code someone else already wrote, so we can use it.
import csv  # built into Python: reads CSV files
import sys  # built into Python: lets us read the words typed after "python tracker.py"

import yfinance as yf  # extra package: gets stock prices from Yahoo Finance


# ---------------------------------------------------------------------------
# Step 1: read the CSV file
# ---------------------------------------------------------------------------
def load_positions(path):
    """Read the CSV and return a list of positions.

    Each position is a dictionary (a "dict"), like:
        {"ticker": "AAPL", "shares": 15.0, "avg_cost": 190.5, "price": 231.4}

    "price" is optional. If the CSV has no price for a row, it is None,
    which means "unknown, go look it up".
    """
    positions = []  # start with an empty list, then add to it

    with open(path, newline="") as f:  # "with" closes the file for us when done
        reader = csv.DictReader(f)  # reads each row using the header names
        for row in reader:
            positions.append(
                {
                    # "account" is optional too. If there's no column, use "".
                    "account": row.get("account") or "",
                    "ticker": row["ticker"].strip().upper(),
                    # CSV values are text, so we turn them into numbers with float()
                    "shares": float(row["shares"]),
                    "avg_cost": float(row["avg_cost"]),
                    # row.get("price") gives None if there's no price column,
                    # or "" if the cell is empty. Both count as "no price".
                    "price": float(row["price"]) if row.get("price") else None,
                }
            )

    return positions


# ---------------------------------------------------------------------------
# Step 2: get today's prices
# ---------------------------------------------------------------------------
def get_prices(tickers):
    """Return a dict of ticker -> latest price, e.g. {"AAPL": 231.4}."""
    prices = {}
    for ticker in tickers:
        # Ask Yahoo for the last 5 days of daily prices.
        # We take 5 days (not 1) so it still works on weekends and holidays.
        # "try / except" means: try this, and if it fails, don't crash.
        try:
            history = yf.Ticker(ticker).history(period="5d")
        except Exception as error:
            print(f"Warning: could not get price for {ticker} ({error.__class__.__name__}), skipping it.")
            continue

        # Today's bar can be empty while the market is open, so drop blank rows.
        history = history.dropna(subset=["Close"])

        if history.empty:
            print(f"Warning: no price found for {ticker}, skipping it.")
            continue  # jump to the next ticker

        # .iloc[-1] means "the last row" (the newest price).
        prices[ticker] = float(history["Close"].iloc[-1])

    return prices


# ---------------------------------------------------------------------------
# Step 3: do the math
# ---------------------------------------------------------------------------
def build_report(positions, prices):
    """Add value, cost, gain and weight to each position."""
    rows = []
    for p in positions:
        price = prices.get(p["ticker"])  # .get() returns None if it's missing
        if price is None:
            continue

        cost = p["shares"] * p["avg_cost"]  # what you paid in total
        value = p["shares"] * price  # what it's worth now
        gain = value - cost  # money made (or lost if negative)
        gain_pct = gain / cost * 100 if cost else 0.0

        rows.append(
            {
                "account": p["account"],
                "ticker": p["ticker"],
                "shares": p["shares"],
                "price": price,
                "value": value,
                "cost": cost,
                "gain": gain,
                "gain_pct": gain_pct,
            }
        )

    # Weight = how much of the whole portfolio each holding is.
    total_value = sum(r["value"] for r in rows)
    for r in rows:
        r["weight"] = r["value"] / total_value * 100 if total_value else 0.0

    # Show the biggest holdings first.
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows


# ---------------------------------------------------------------------------
# Step 4: print a nice table
# ---------------------------------------------------------------------------
def print_report(rows):
    # f-strings let us drop values into text. ":>10" means "right-align in 10 spaces",
    # ",.2f" means "commas and 2 decimals", "+" means "always show + or -".
    header = f"{'Account':<12}{'Ticker':<8}{'Shares':>10}{'Price':>12}{'Value':>14}{'Gain $':>13}{'Gain %':>9}{'Weight':>9}"
    print(header)
    print("-" * len(header))

    for r in rows:
        print(
            f"{r['account']:<12}"
            f"{r['ticker']:<8}"
            f"{r['shares']:>10,.2f}"
            f"{r['price']:>12,.2f}"
            f"{r['value']:>14,.2f}"
            f"{r['gain']:>+13,.2f}"
            f"{r['gain_pct']:>+8.1f}%"
            f"{r['weight']:>8.1f}%"
        )

    total_value = sum(r["value"] for r in rows)
    total_cost = sum(r["cost"] for r in rows)
    total_gain = total_value - total_cost
    total_pct = total_gain / total_cost * 100 if total_cost else 0.0

    print("-" * len(header))
    print(f"{'TOTAL':<20}{'':>10}{'':>12}{total_value:>14,.2f}{total_gain:>+13,.2f}{total_pct:>+8.1f}%{100:>8.1f}%")


# ---------------------------------------------------------------------------
# Step 5 (optional): save a pie chart
# ---------------------------------------------------------------------------
def save_chart(rows, filename="allocation.png"):
    # We import matplotlib here, not at the top, so the script still works
    # for people who haven't installed it and don't use --chart.
    import matplotlib

    matplotlib.use("Agg")  # draw to a file, no window needed
    import matplotlib.pyplot as plt

    labels = [r["ticker"] for r in rows]  # the same ticker can show up once per account
    sizes = [r["value"] for r in rows]

    plt.figure(figsize=(6, 6))
    plt.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
    plt.title("Portfolio allocation")
    plt.savefig(filename, dpi=150, bbox_inches="tight")
    print(f"\nSaved chart to {filename}")


# ---------------------------------------------------------------------------
# This part runs when you type "python tracker.py"
# ---------------------------------------------------------------------------
def main():
    # sys.argv is the list of words you typed. sys.argv[0] is "tracker.py".
    args = sys.argv[1:]
    want_chart = "--chart" in args
    files = [a for a in args if not a.startswith("--")]
    path = files[0] if files else "sample_portfolio.csv"

    positions = load_positions(path)

    # Use prices already in the CSV (from Robinhood) when we have them.
    prices = {p["ticker"]: p["price"] for p in positions if p["price"] is not None}

    # Only ask Yahoo for tickers that are still missing a price.
    missing = [p["ticker"] for p in positions if p["price"] is None]
    if missing:
        prices.update(get_prices(missing))
    rows = build_report(positions, prices)

    if not rows:
        print("No prices found. Check your tickers and internet connection.")
        return

    print(f"\nPortfolio from {path}\n")
    if missing:
        print(f"(Prices for {', '.join(missing)} came from Yahoo Finance.)\n")
    print_report(rows)

    if want_chart:
        save_chart(rows)


# This line means: only run main() if this file is run directly,
# not when another file imports it.
if __name__ == "__main__":
    main()
