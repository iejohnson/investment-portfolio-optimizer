# Portfolio Optimizer
Author: Isabella Johnson

A Python program that splits a budget across 20 stocks and ETFs to get the
highest return or the lowest risk, while following limits on each asset and sector.

- Max return: greedy method written from scratch
- Min risk: linear program solved with PuLP (minimizes mean absolute deviation)
- Interactive chart with sliders and scenario buttons (matplotlib)

Results use past monthly returns (Nov 2023 – Oct 2026), not future predictions.

## Demo
<img width="1620" height="1080" alt="portfolio_ex" src="https://github.com/user-attachments/assets/8de418b7-96e9-4b79-ab24-d875dfcef046" />


## Data
`prices.csv` holds monthly-adjusted closing prices for the 20 tickers
(Nov 2023 – Oct 2026), downloaded once with `download_prices.py` using yfinance.
You don't need to run it again; the program only reads `prices.csv`.
(To re-download: `pip install yfinance`, then `python download_prices.py`.)

## Slides
`Portfolio_Optimizer.pptx` (also as `Portfolio_Optimizer.pdf` for viewing in the browser)

## How to run
pip install -r requirements.txt
python portfolio_optimizer.py

Note: requires PuLP version 3 (PuLP 4 changed its API).
