#!/usr/bin/env python3
"""Investment portfolio tracker.

- Enter holdings: ticker, buy price, share quantity.
- Validates tickers against constituents.csv (S&P 500 list).
- Looks up current prices in prices.csv (Symbol,Price) - edit it any time.
- Computes invested capital, market value, and gain/loss per holding.
- Appends a timestamped summary to portfolio_summary.csv (csv module).

Usage:
    python portfolio.py            # interactive menu
    python portfolio.py --demo     # run with sample holdings, no prompts
"""
import argparse
import csv
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONSTITUENTS_FILE = os.path.join(BASE_DIR, "constituents.csv")
PRICES_FILE = os.path.join(BASE_DIR, "prices.csv")
SUMMARY_FILE = os.path.join(BASE_DIR, "portfolio_summary.csv")

SUMMARY_HEADER = [
    "Timestamp", "Ticker", "Company", "Sector", "Shares", "Avg Buy Price",
    "Invested", "Current Price", "Market Value", "Gain/Loss $", "Gain/Loss %",
]


# ----------------------------------------------------------------- file IO
def load_constituents(path=CONSTITUENTS_FILE):
    """Return {symbol: {"name":..., "sector":...}}; empty dict if file missing."""
    info = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                info[row["Symbol"].strip().upper()] = {
                    "name": row["Security"].strip(),
                    "sector": row["GICS Sector"].strip(),
                }
    except FileNotFoundError:
        print(f"Warning: {os.path.basename(path)} not found; ticker validation disabled.")
    return info


def load_prices(path=PRICES_FILE):
    """Return {symbol: price} from a Symbol,Price CSV."""
    prices = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    prices[row["Symbol"].strip().upper()] = float(row["Price"])
                except (ValueError, KeyError, AttributeError):
                    continue  # skip malformed rows
    except FileNotFoundError:
        print(f"Warning: {os.path.basename(path)} not found; no prices available.")
    return prices


# ------------------------------------------------------------ portfolio ops
def add_position(portfolio, ticker, buy_price, shares):
    """Add a buy. Repeat buys of one ticker merge at a weighted-average price."""
    ticker = ticker.strip().upper()
    if not ticker:
        raise ValueError("Ticker cannot be empty.")
    if buy_price <= 0 or shares <= 0:
        raise ValueError("Buy price and shares must be greater than zero.")
    pos = portfolio.setdefault(ticker, {"shares": 0.0, "cost": 0.0})
    pos["shares"] += shares
    pos["cost"] += buy_price * shares


def build_summary(portfolio, prices, constituents):
    """Return (rows, totals). Holdings with no known price are flagged."""
    rows = []
    total_invested = total_value = 0.0
    for ticker, pos in sorted(portfolio.items()):
        shares, invested = pos["shares"], pos["cost"]
        avg_buy = invested / shares
        price = prices.get(ticker)
        meta = constituents.get(ticker, {})
        row = {
            "ticker": ticker,
            "company": meta.get("name", "Unknown"),
            "sector": meta.get("sector", "Unknown"),
            "shares": shares,
            "avg_buy": avg_buy,
            "invested": invested,
            "price": price,
            "value": None, "gain": None, "pct": None,
        }
        if price is not None:
            row["value"] = price * shares
            row["gain"] = row["value"] - invested
            row["pct"] = row["gain"] / invested * 100
            total_value += row["value"]
            total_invested += invested   # only count priced holdings in totals
        rows.append(row)
    gain = total_value - total_invested
    totals = {
        "invested": total_invested,
        "value": total_value,
        "gain": gain,
        "pct": (gain / total_invested * 100) if total_invested else 0.0,
    }
    return rows, totals


def log_summary(rows, totals, path=SUMMARY_FILE):
    """Append this run's summary to the CSV log (header written once)."""
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(SUMMARY_HEADER)
        for r in rows:
            w.writerow([
                ts, r["ticker"], r["company"], r["sector"],
                f"{r['shares']:.4f}".rstrip("0").rstrip("."),
                f"{r['avg_buy']:.2f}", f"{r['invested']:.2f}",
                "N/A" if r["price"] is None else f"{r['price']:.2f}",
                "N/A" if r["value"] is None else f"{r['value']:.2f}",
                "N/A" if r["gain"] is None else f"{r['gain']:.2f}",
                "N/A" if r["pct"] is None else f"{r['pct']:.2f}",
            ])
        w.writerow([ts, "TOTAL", "", "", "", "", f"{totals['invested']:.2f}", "",
                    f"{totals['value']:.2f}", f"{totals['gain']:.2f}",
                    f"{totals['pct']:.2f}"])
    return path


# ------------------------------------------------------------------ display
def money(x):
    if x is None:
        return "N/A"
    return f"-${abs(x):,.2f}" if x < 0 else f"${x:,.2f}"


def print_summary(rows, totals):
    if not rows:
        print("\nPortfolio is empty.")
        return
    print(f"\n{'Ticker':<7}{'Company':<24}{'Shares':>9}{'Avg Buy':>11}"
          f"{'Price':>11}{'Value':>13}{'Gain/Loss':>13}{'%':>9}")
    print("-" * 97)
    for r in rows:
        pct = "N/A" if r["pct"] is None else f"{r['pct']:+.2f}%"
        print(f"{r['ticker']:<7}{r['company'][:22]:<24}{r['shares']:>9g}"
              f"{money(r['avg_buy']):>11}{money(r['price']):>11}"
              f"{money(r['value']):>13}{money(r['gain']):>13}{pct:>9}")
    print("-" * 97)
    print(f"Total invested : {money(totals['invested'])}")
    print(f"Market value   : {money(totals['value'])}")
    print(f"Total gain/loss: {money(totals['gain'])} ({totals['pct']:+.2f}%)")
    missing = [r["ticker"] for r in rows if r["price"] is None]
    if missing:
        print(f"\nNote: no price in prices.csv for {', '.join(missing)}; "
              "excluded from totals.")


# -------------------------------------------------------------- interaction
def ask_float(prompt):
    while True:
        raw = input(prompt).strip().replace(",", "").lstrip("$")
        try:
            val = float(raw)
            if val > 0:
                return val
        except ValueError:
            pass
        print("  Please enter a number greater than 0.")


def prompt_add(portfolio, constituents):
    ticker = input("Ticker symbol: ").strip().upper()
    if not ticker:
        print("  Cancelled.")
        return
    if constituents and ticker not in constituents:
        if input(f"  {ticker} is not in the S&P 500 list. Add anyway? (y/n): ").lower() != "y":
            return
    price = ask_float("Buy price per share: ")
    shares = ask_float("Number of shares: ")
    add_position(portfolio, ticker, price, shares)
    name = constituents.get(ticker, {}).get("name", ticker)
    print(f"  Added {shares:g} x {name} @ ${price:,.2f}")


def finish(portfolio, prices, constituents):
    rows, totals = build_summary(portfolio, prices, constituents)
    print_summary(rows, totals)
    if rows:
        path = log_summary(rows, totals)
        print(f"\nSummary logged to {os.path.basename(path)}")


def interactive():
    constituents, prices = load_constituents(), load_prices()
    portfolio = {}
    print(f"Portfolio Tracker  ({len(constituents)} tickers, {len(prices)} prices loaded)")
    menu = "\n[A]dd holding  [R]emove holding  [V]iew  [S]ave & quit  [Q]uit without saving"
    while True:
        print(menu)
        choice = input("> ").strip().lower()
        try:
            if choice == "a":
                prompt_add(portfolio, constituents)
            elif choice == "r":
                t = input("Ticker to remove: ").strip().upper()
                print("  Removed." if portfolio.pop(t, None) else "  Not in portfolio.")
            elif choice == "v":
                print_summary(*build_summary(portfolio, prices, constituents))
            elif choice == "s":
                finish(portfolio, prices, constituents)
                return
            elif choice == "q":
                return
            else:
                print("  Unknown option.")
        except ValueError as e:
            print(f"  Error: {e}")
        except (EOFError, KeyboardInterrupt):
            print()
            return


def demo():
    constituents, prices = load_constituents(), load_prices()
    portfolio = {}
    for t, p, s in [("AAPL", 180.00, 10), ("MSFT", 400.00, 5), ("TSLA", 350.00, 8),
                    ("KO", 60.00, 25), ("AAPL", 200.00, 5)]:
        add_position(portfolio, t, p, s)
    finish(portfolio, prices, constituents)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Investment portfolio tracker")
    ap.add_argument("--demo", action="store_true", help="run with sample holdings")
    args = ap.parse_args()
    demo() if args.demo else interactive()
