import yfinance as yf

tickers = ['AAPL', 'MSFT', 'GOOGL', 'NVDA', 'AMD', 'MU', 'ORCL',   # Technology
           'AMZN', 'TSLA',                                         # Consumer discretionary
           'KO', 'PG',                                             # Consumer staples
           'JNJ', 'LLY',                                           # Healthcare
           'JPM', 'V', 'PYPL',                                     # Financials
           'XOM',                                                  # Energy
           'VOO', 'TLT', 'GLD']                                    # Broad market / defensive ETFs

data = yf.download(tickers, start="2023-11-01", end="2026-11-01",
                   auto_adjust=True, progress=False, threads=False)
data["Close"].to_csv("prices.csv")
