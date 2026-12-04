"""Backtest and performance calculations from the group Colab export."""

import numpy as np
import pandas as pd


def backtest(rets, stock_target, contribution, us_share_start,
             fee_flat, spread, rebal_months):
    """Month-by-month backtest of an equities/bonds portfolio with monthly contributions.
    rets: simple monthly EUR returns of IVV, VEU, AGG (the first row is empty).
    Decisions at the end of month t use prices up to t and earn the returns of t+1."""
    R = rets[['IVV', 'VEU', 'AGG']].values
    months = rets.index.month
    T = len(rets)

    h = np.zeros(3)                    # EUR held in IVV, VEU, AGG after trading
    ret = np.full(T, np.nan)           # monthly portfolio return (none in the first month)
    wealth = np.zeros(T)               # account value after trading
    stock_w = np.zeros(T)              # equity weight after trading
    cost = np.zeros(T)                 # trading costs paid in the month
    rebalanced = np.zeros(T, dtype=bool)

    for t in range(T):
        # 1. markets move: holdings earn this month's returns
        if t > 0:
            h = h * (1 + R[t])
        W = h.sum()                     # account value before this month's trades

        # 2. trading at the close of month t
        if t == 0:                      # first month: buy the starting allocation
            cost[t] = fee_flat + spread * contribution
            invest = contribution - cost[t]
            h = invest * np.array([stock_target * us_share_start,
                                   stock_target * (1 - us_share_start),
                                   1 - stock_target])

        elif months[t] in rebal_months: # June and December: full rebalance
            total = W + contribution
            equity_total = h[:2].sum()
            eq_split = h[:2] / equity_total if equity_total else np.array(
                [us_share_start, 1 - us_share_start]
            )
            target = np.array([stock_target * total * eq_split[0],
                               stock_target * total * eq_split[1],
                               (1 - stock_target) * total])
            traded = np.abs(target - h).sum()        # everything bought or sold, incl. the new cash
            cost[t] = fee_flat + spread * traded
            h = target * (total - cost[t]) / total   # costs taken proportionally from all holdings
            rebalanced[t] = True

        else:                           # other months: the contribution steers the weights
            cost[t] = fee_flat + spread * contribution
            invest = contribution - cost[t]
            gap = stock_target * (W + invest) - h[:2].sum()   # EUR missing in equities to reach the target
            to_stocks = min(max(gap, 0), invest)              # fill the gap, never more than the contribution
            if to_stocks:
                h[:2] = h[:2] + to_stocks * h[:2] / h[:2].sum()
            h[2] = h[2] + invest - to_stocks                  # the rest goes to bonds

        # 3. record the month
        wealth[t] = h.sum()
        stock_w[t] = h[:2].sum() / wealth[t]
        if t > 0:
            ret[t] = (wealth[t] - contribution) / wealth[t-1] - 1

    return pd.DataFrame({'ret': ret, 'wealth': wealth, 'stock_weight': stock_w,
                         'cost': cost, 'rebalanced': rebalanced}, index=rets.index)


def performance_metrics(bt):
    # monthly returns after costs from Section 1 (the first month has no return)
    d = bt[['ret_ptf', 'ret_bm', 'rf']].dropna()
    p, s, rf = d['ret_ptf'], d['ret_bm'], d['rf']   # p = strategy, s = benchmark (as in Lecture 3)

    # excess returns over the euro risk-free rate
    p_ex, s_ex = p - rf, s - rf

    # alpha and beta without running a regression (Lecture 3, section 3.3)
    beta  = p_ex.cov(s_ex) / s_ex.var()
    alpha = p_ex.mean() - beta * s_ex.mean()        # monthly, decimal

    # annualized Sharpe ratio: means scale with time, volatilities with its square root
    SR_ptf = (12 * p_ex.mean()) / (np.sqrt(12) * p_ex.std())
    SR_bm  = (12 * s_ex.mean()) / (np.sqrt(12) * s_ex.std())

    # information ratio against the 60/40 benchmark
    tracking_error = p - s
    tracking_volatility = tracking_error.std()
    IR = (12 * tracking_error.mean()) / (np.sqrt(12) * tracking_volatility) if tracking_volatility else np.nan

    results = pd.DataFrame({
        'Strategy':  [12 * p.mean(), np.sqrt(12) * p.std(), SR_ptf, 1200 * alpha, beta, IR],
        'Benchmark': [12 * s.mean(), np.sqrt(12) * s.std(), SR_bm,  0.0,          1.0,  np.nan]},
        index=['Annualized return (%)', 'Annualized volatility (%)', 'Sharpe ratio',
               'Alpha (% p.a.)', 'Beta', 'Information ratio'])
    results.loc[['Annualized return (%)', 'Annualized volatility (%)']] *= 100   # decimal -> percent
    return results
