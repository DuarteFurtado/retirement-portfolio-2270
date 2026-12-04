"""Integration point for the group's shared notebook functions."""

from dataclasses import dataclass

import pandas as pd
import streamlit as st
import yfinance as yf

from portfolio_model import backtest, performance_metrics


START_DATE = "2007-03-01"
END_DATE = "2026-01-01"
TICKERS = ["IVV", "VEU", "AGG"]
FX_TICKER = "EURUSD=X"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=IR3TIB01EZM156N"
CONTRIBUTION = 500
US_SHARE = 0.45
FLAT_FEE = 1.0
SPREAD = 0.0005
REBALANCE_MONTHS = (6, 12)


class BacktestDataError(RuntimeError):
    """A provider returned no usable backtest data."""


@st.cache_data(ttl=86400, show_spinner=False)
def load_inputs() -> tuple[pd.DataFrame, pd.Series]:
    download_options = dict(
        start=START_DATE, end=END_DATE, interval="1mo", auto_adjust=True,
        progress=False, timeout=15, threads=False,
    )
    try:
        etf = yf.download(TICKERS, **download_options)["Close"].tz_localize(None)
        fx = yf.download(FX_TICKER, **download_options)["Close"].tz_localize(None)
        prices_usd = etf[TICKERS].copy()
        prices_usd["EURUSD"] = fx[FX_TICKER]
        prices_usd = prices_usd.dropna()
        if len(prices_usd) < 2:
            raise ValueError("Insufficient overlapping price and exchange-rate observations.")
        expected_months = pd.period_range(START_DATE, pd.Timestamp(END_DATE) - pd.Timedelta(days=1), freq="M")
        if not prices_usd.index.to_period("M").equals(expected_months):
            raise ValueError("The monthly price sample is incomplete.")
        returns = prices_usd[TICKERS].div(prices_usd["EURUSD"], axis=0).pct_change()
    except Exception as error:
        raise BacktestDataError("Yahoo Finance did not provide the full monthly price and FX sample.") from error

    try:
        rf = pd.read_csv(FRED_URL, index_col=0, parse_dates=True).iloc[:, 0]
        rf = (pd.to_numeric(rf, errors="coerce") / 1200).shift(1).reindex(returns.index)
        if rf.iloc[1:].count() < 2:
            raise ValueError("Insufficient overlapping risk-free observations.")
    except Exception as error:
        raise BacktestDataError("FRED did not provide usable monthly euro rates.") from error
    return returns, rf


@dataclass
class BacktestResult:
    performance: pd.DataFrame
    portfolio_metrics: pd.DataFrame
    relative_metrics: pd.DataFrame
    assumptions: dict[str, str]


def run_scenario(
    strategy_equity_weight: float, benchmark_equity_weight: float
) -> BacktestResult:
    """Run the notebook's monthly backtest and adapt the outputs for Streamlit."""
    returns, rf = load_inputs()
    model_args = (CONTRIBUTION, US_SHARE, FLAT_FEE, SPREAD, REBALANCE_MONTHS)
    strategy = backtest(returns, strategy_equity_weight, *model_args)
    benchmark = backtest(returns, benchmark_equity_weight, *model_args)
    bt = pd.DataFrame({"ret_ptf": strategy["ret"], "ret_bm": benchmark["ret"], "rf": rf})
    performance = (1 + bt[["ret_ptf", "ret_bm"]].fillna(0)).cumprod()
    performance.columns = ["Strategy", "Benchmark"]
    metrics = performance_metrics(bt)
    relative = metrics.iloc[3:][["Strategy"]].rename(columns={"Strategy": "Strategy vs. benchmark"})
    metric_sample = bt.dropna()
    assumptions = {
        "Price sample": f"{returns.index[0]:%b %Y} to {returns.index[-1]:%b %Y}, monthly adjusted close",
        "Metrics sample": (
            f"{metric_sample.index[0]:%b %Y} to {metric_sample.index[-1]:%b %Y} "
            f"({len(metric_sample)} months with returns and risk-free rates)"
        ),
        "Backtest currency": "EUR, using Yahoo Finance EUR/USD rates. No currency hedge.",
        "Contributions": "€500 at each month-end, directed to the underweight asset class up to target.",
        "Initial equity split": "45% IVV / 55% VEU. Relative weights drift thereafter.",
        "Rebalance": "June and December month-end, equity vs. bonds.",
        "Trading costs": "€1 per transaction date plus 0.05% of the traded amount. Taxes excluded.",
        "Benchmark": "60% equity / 40% bonds using the same assets, rules and costs.",
        "Risk-free rate": "FRED three-month euro-area interbank rate, converted to a monthly rate and lagged one month.",
    }
    return BacktestResult(performance, metrics.iloc[:3].round(2), relative.round(2), assumptions)
