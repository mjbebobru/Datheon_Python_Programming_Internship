# Portfolio Tracker

Run:  `python3 portfolio.py`  (interactive)   or   `python3 portfolio.py --demo`

Requires Python 3.7+. No third-party packages.

## Files
- `portfolio.py`   - the program
- `constituents.csv` - S&P 500 list (symbol, name, sector); used to validate tickers
  and show company names. Source: github.com/datasets/s-and-p-500-companies
- `prices.csv`     - current prices (`Symbol,Price`). **Sample values for 15 tickers - edit/extend them.**
  The constituents file contains no prices, so prices come from here.
- `portfolio_summary.csv` - created on first save; each save appends one timestamped
  block (one row per holding + a TOTAL row), so it works as a history log.

## Behavior
- Buying the same ticker twice merges into one position at a weighted-average price.
- Tickers with no price in `prices.csv` are shown as N/A and excluded from totals.
- Holdings live in memory per session (a dict); the CSV log is the persistent record.
