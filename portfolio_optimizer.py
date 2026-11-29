# note: use PuLP version 3 (pip install "pulp<4") since PuLP 4 changed its API
import pulp 
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, RadioButtons, Button
from abc import ABC, abstractmethod

# CONSTANTS
PRICES_CSV = "prices.csv"

# chart colors
GREEN = "#1E7B4A"
RED = "#C62828"
BLACK = "#111412"
GRAY = "#D9DEDA"

# creating a dictionary with the tickers and their corresponding sectors
SECTORS = {
    'AAPL':  'Technology',              # Apple
    'MSFT':  'Technology',              # Microsoft
    'NVDA':  'Technology',              # NVIDIA
    'AMD':   'Technology',              # Advanced Micro Devices
    'MU':    'Technology',              # Micron Technology
    'ORCL':  'Technology',              # Oracle
    'GOOGL': 'Technology',              # Alphabet (Google)
    'AMZN':  'Consumer Discretionary',  # Amazon
    'TSLA':  'Consumer Discretionary',  # Tesla
    'KO':    'Consumer Staples',        # Coca-Cola
    'PG':    'Consumer Staples',        # Procter & Gamble
    'JNJ':   'Healthcare',              # Johnson & Johnson
    'LLY':   'Healthcare',              # Eli Lilly
    'JPM':   'Financials',              # JPMorgan Chase
    'V':     'Financials',              # Visa
    'PYPL':  'Financials',              # PayPal
    'XOM':   'Energy',                  # Exxon Mobil
    'VOO':   'Broad Market',            # Vanguard S&P 500 ETF
    'TLT':   'Defensive',               # iShares 20+ Year Treasury Bond ETF
    'GLD':   'Defensive',               # SPDR Gold Shares ETF
}

# FUNCTIONS
# this function will read stocks from a CSV file and return monthly returns
def get_monthly_returns(file_path):

    with open(file_path, 'r') as f:
        lines = f.readlines()
        header = lines[0].strip().split(',')

        # skip the first column, since its the date
        tickers = header[1:]  

        month_end_price = {}

        for line in lines[1:]:
            values = line.strip().split(',')

            # only use lines with no missing values
            if '' not in values:
                date = values[0][:7]
                month_end_price[date] = [float(value) for value in values[1:]]

        price_list = list(month_end_price.values())
        returns = {}

        # using return = (new_price - old_price) / old_price
        for i, t in enumerate(tickers):
            returns[t] = [(price_list[m][i] - price_list[m-1][i]) / price_list[m-1][i] for m in range(1, len(price_list))]
        return returns


def load_assets(prices_path, sectors):
    returns = get_monthly_returns(prices_path)
    assets = []
    for ticker, sector in sectors.items():
        if ticker in returns:
            asset = Asset(ticker, sector, returns[ticker])
            assets.append(asset)
        else:
            print(f"Warning: No returns data for ticker {ticker}. Skipping.")
    return assets

# CLASSES
class Asset:
    """
    This class gives one stock or ETF and the historical stats.
    It will store the ticker, sector, and list of monthly returns, 
    calculate the expected return, and measure the asset's risk by looking
    at how far monthly returns are from the average.
    """
    def __init__(self, ticker, sector, returns):
        self.ticker = ticker
        self.sector = sector
        self.returns = returns
        self.expected_return = sum(returns) / len(returns)

    def __repr__(self):
        return f"{self.ticker} ({self.sector}): {self.expected_return:.2%} per month"
   
    def mean_abs_deviation(self):
        mean_return = self.expected_return
        return sum(abs(r - mean_return) for r in self.returns) / len(self.returns)

class Portfolio:
    """
    This holds an allocation (dollars per ticker), and reports the 
    totals and expected return along with sector info
    """

    def __init__(self, assets, allocation, budget):
        self.allocation = allocation
        self.assets = assets
        self.budget = budget

    # add up values to find total invested amount
    def total_invested(self):
        return sum(self.allocation.values())

    # estimating overall return
    def expected_return(self):
        potential_returns = 0

        # go through assets and add up potential returns
        for asset in self.assets:
            estimate = asset.expected_return * self.allocation[asset.ticker]
            potential_returns += estimate

        total = self.total_invested()
        try:
            return potential_returns/total
        except ZeroDivisionError:
            return 0

    # finding the total amount invested per sector
    def sector_totals(self):
        totals = {}
        for asset in self.assets:
            dollars = self.allocation[asset.ticker]
            totals[asset.sector] = totals.get(asset.sector, 0) + dollars
        return totals

    # risk/how far monthly returns are from their average
    def mean_abs_deviation(self):
        total = self.total_invested()
        if total == 0:
            return 0
        num_months = len(self.assets[0].returns)
        monthly = [sum(a.returns[m] * self.allocation[a.ticker] for a in self.assets) / total
                   for m in range(num_months)]
        avg = sum(monthly) / num_months
        return sum(abs(r - avg) for r in monthly) / num_months

    # expected gain per month in dollars, based on past average returns
    def expected_gain(self):
        return sum(asset.expected_return * self.allocation[asset.ticker]
                   for asset in self.assets)

class Optimizer(ABC):
    """ 
    This class stores the assets, budget, and limits.
    This includes a maximum per asset and a maximum per sector.
    Subclasses define the goal (maximize return or minimize risk) and 
    optimize() will return the result as a portfolio.
    """
    def __init__(self, assets, budget, max_per_asset, sector_limits=None):
        if budget <= 0:
            raise ValueError("Budget must be greater than 0")
        if not 0 < max_per_asset <= 100:
            raise ValueError("Max percent per asset must be between 0 and 100")
        
        self.assets = assets
        self.budget = budget
        # find how many dollars given percent is
        self.asset_cap = (max_per_asset / 100) * budget
        # {sector: max dollars}
        self.sector_caps = {}

        # allowing for maximum sector limits per budget
        # ex. no more than 60% of budget in tech sector
        if sector_limits:
            for sector, percent in sector_limits.items():
                self.sector_caps[sector] = (percent / 100) * budget


    # return sector limit (can use whole budget if no limit provided)
    def sector_cap(self, sector):
        return self.sector_caps.get(sector, self.budget)

    @abstractmethod
    def optimize(self):
        """Find the best allocation and return it as a Portfolio.
        Abstract so each subclass overrides this with its own method."""
    
class MaxReturnOptimizer(Optimizer):
    """
    This will find the allocations with the highest expected return
    (using the historical data) that stays within the budget and limits.
    """

    # using greedy method to max out highest expected return assets first
    def optimize(self):

        # start every ticker at 0 dollar allocation
        allocation = {x.ticker : 0 for x in self.assets}
        # total amount spent per sector
        sector_spend = {}
        remaining = self.budget

        # sort assets by expected return, highest first
        sorted_assets = sorted(self.assets, key=lambda x: x.expected_return, reverse=True)

        for asset in sorted_assets:
            # find how much can be spent on this asset
            max_asset_spend = min(self.asset_cap, remaining, self.sector_cap(asset.sector) - sector_spend.get(asset.sector, 0))

            # only allocate to assets with positive expected 
            # return and that there is money left to allocate
            if max_asset_spend > 0 and asset.expected_return > 0:
                allocation[asset.ticker] = max_asset_spend
                remaining -= max_asset_spend
                sector_spend[asset.sector] = sector_spend.get(asset.sector, 0) + max_asset_spend
        
        return Portfolio(self.assets, allocation, self.budget)

class MinRiskOptimizer(Optimizer):
    """
    This will find the allocation with the lowest risk, using mean absolute deviation,
    that still meets the minimum expected return
    """

    def __init__(self, assets, budget, max_per_asset, min_return, sector_limits=None):
        super().__init__(assets, budget, max_per_asset, sector_limits)
        # convert from percent to decimal
        self.min_return = min_return / 100         

    def optimize(self):
        prob = pulp.LpProblem("min_risk", pulp.LpMinimize)

        # dollars in each asset: between 0 and the per-asset cap
        dollars = {x.ticker: pulp.LpVariable(x.ticker, lowBound=0, upBound=self.asset_cap)
                   for x in self.assets}

        # one deviation variable per month
        num_months = len(self.assets[0].returns)
        deviation = [pulp.LpVariable(f"devi_{m}", lowBound=0) for m in range(num_months)]

        # objective: make the total deviation as small as possible
        prob += pulp.lpSum(deviation)

        # invest the whole budget
        prob += pulp.lpSum(dollars.values()) == self.budget

        # meet the minimum expected return
        prob += pulp.lpSum(x.expected_return * dollars[x.ticker]
                           for x in self.assets) >= self.min_return * self.budget

        # sector limits (only the sectors the user limited)
        for sector, cap in self.sector_caps.items():
            prob += pulp.lpSum(dollars[x.ticker] for x in self.assets
                               if x.sector == sector) <= cap

        # deviation for each month: dev >= |portfolio's gap from its average|
        for m in range(num_months):
            gap = pulp.lpSum((x.returns[m] - x.expected_return) * dollars[x.ticker]
                             for x in self.assets)
            prob += deviation[m] >= gap
            prob += deviation[m] >= -gap

        prob.solve(pulp.PULP_CBC_CMD(msg=False))

        if pulp.LpStatus[prob.status] != "Optimal":
            print("No portfolio meets these limits. Try a lower minimum return or looser limits.")
            return None

        allocation = {t: max(0, round(v.value() or 0, 2)) for t, v in dollars.items()}
        return Portfolio(self.assets, allocation, self.budget)


def interactive_demo(assets):
    """Sliders set the rules; the charts show the result the optimizer picks."""
    tickers = [a.ticker for a in assets]
    sector_names = sorted({a.sector for a in assets})

    fig, (ax, ax_sec) = plt.subplots(1, 2, figsize=(13, 7.5),
                                     gridspec_kw={"width_ratios": [3, 1]})
    plt.subplots_adjust(left=0.07, right=0.97, bottom=0.38, wspace=0.55)

    s_budget = Slider(fig.add_axes([0.25, 0.27, 0.45, 0.03]), "Budget ($)",
                      1000, 50000, valinit=10000, valstep=1000,
                      color=GREEN, initcolor="none")
    s_cap = Slider(fig.add_axes([0.25, 0.22, 0.45, 0.03]), "Rule: max per asset (%)",
                   5, 100, valinit=25, valstep=5, color=GREEN, initcolor="none")
    s_sector = Slider(fig.add_axes([0.25, 0.17, 0.45, 0.03]), "Rule: max per sector (%)",
                      10, 100, valinit=100, valstep=5, color=GREEN, initcolor="none")
    s_minret = Slider(fig.add_axes([0.25, 0.12, 0.45, 0.03]), "Rule: min return (%/month)",
                      0, 6, valinit=1.5, valstep=0.25, color=GREEN, initcolor="none")

    # toggle sits to the right of the sliders, away from the charts
    mode = RadioButtons(fig.add_axes([0.82, 0.13, 0.14, 0.15]), ("Max return", "Min risk"))

    def update(val):
        min_risk = mode.value_selected == "Min risk"
        s_minret.ax.set_visible(min_risk)              # only matters in Min risk mode

        limits = {s: s_sector.val for s in sector_names}    # same limit for every sector
        if min_risk:
            opt = MinRiskOptimizer(assets, s_budget.val, s_cap.val, s_minret.val,
                                   sector_limits=limits)
        else:
            opt = MaxReturnOptimizer(assets, s_budget.val, s_cap.val, sector_limits=limits)
        p = opt.optimize()

        ax.clear()
        ax_sec.clear()

        if p is None:
            ax.set_title("No portfolio meets these rules.\n"
                         "Try a lower minimum return or looser limits.", color=RED)
        else:
            # asset bars: black when the asset is at its limit, green when it has room
            amounts = [p.allocation[t] for t in tickers]
            colors = [BLACK if amt >= opt.asset_cap - 0.01 else GREEN for amt in amounts]
            bars = ax.bar(tickers, amounts, color=colors)
            ax.bar_label(bars, labels=[f"\\${amt:,.0f}" if amt > 0 else "" for amt in amounts],
                         rotation=90, padding=3, fontsize=8)
            ax.set_ylim(0, max(amounts) * 1.35)
            ax.set_ylabel("Dollars invested")
            ax.set_xticks(range(len(tickers)))
            ax.set_xticklabels(tickers, rotation=45, ha="right")
            ax.set_title(f"{mode.value_selected}: expected gain \\${p.expected_gain():,.0f}/month "
                         f"({p.expected_return():.2%}), risk {p.mean_abs_deviation():.2%}\n"
                         f"Invested \\${p.total_invested():,.0f} of \\${s_budget.val:,.0f}"
                         f"   |   black = at its limit   |   based on past data", color=BLACK)

            # sector bars: gray = the limit, green = room left, black = full
            totals = p.sector_totals()
            sector_limits = [opt.sector_cap(s) for s in sector_names]
            used = [totals.get(s, 0) for s in sector_names]
            fill = [BLACK if u >= lim - 0.01 and lim < opt.budget else GREEN
                    for u, lim in zip(used, sector_limits)]
            ax_sec.barh(sector_names, sector_limits, color=GRAY)
            ax_sec.barh(sector_names, used, color=fill)
            ax_sec.set_xlim(0, s_budget.val)
            ax_sec.set_title("Dollars per sector\n(gray = limit, black = full)")

        fig.canvas.draw_idle()

    # scenario buttons: (mode, budget, max per asset, max per sector, min return)
    scenarios = {
        "Start":          ("Max return", 10000, 25, 100, 1.5),
        "Sector max 30%": ("Max return", 10000, 25, 30, 1.5),
        "Lowest risk":    ("Min risk",   10000, 25, 30, 1.5),
        "Impossible":     ("Min risk",   10000, 25, 30, 6),
    }

    def apply_scenario(values):
        mode_name, budget, cap, sector_max, minret = values
        mode.set_active(["Max return", "Min risk"].index(mode_name))
        s_budget.set_val(budget)
        s_cap.set_val(cap)
        s_sector.set_val(sector_max)
        s_minret.set_val(minret)

    # keep the buttons in a list so they keep responding
    buttons = []
    for i, (name, values) in enumerate(scenarios.items()):
        b = Button(fig.add_axes([0.08 + i * 0.21, 0.03, 0.19, 0.06]), name)
        b.on_clicked(lambda event, v=values: apply_scenario(v))
        buttons.append(b)

    # run update() whenever a slider moves or the toggle is clicked
    for s in (s_budget, s_cap, s_sector, s_minret):
        s.on_changed(update)
    mode.on_clicked(update)

    update(None)        # draw the first chart
    plt.show()

def main():
    assets = load_assets(PRICES_CSV, SECTORS)
    interactive_demo(assets)

if __name__ == "__main__":
    main()