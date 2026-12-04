import altair as alt
import pandas as pd
import streamlit as st

from notebook_adapter import BacktestDataError, run_scenario


BASE_EQUITY_PERCENT = 70
BENCHMARK_EQUITY_PERCENT = 60
EQUITY_TARGET_KEY = "strategy_equity_target"
ASSET_COLORS = ["#FF6F7D", "#C6B9BC"]
RETURN_SERIES = ["Strategy", "Benchmark", "Base strategy (70/30)"]


def show_return_chart(series: pd.DataFrame, value_label: str) -> None:
    points = series.rename_axis("Date").reset_index().melt(
        id_vars="Date", var_name="Portfolio", value_name="Value"
    )
    visible_series = [name for name in RETURN_SERIES if name in series.columns]
    portfolio = alt.Legend(title=None, orient="top", values=visible_series)
    chart = alt.Chart(points).mark_line(strokeWidth=2.5).encode(
        x=alt.X("Date:T", title="Date"),
        y=alt.Y("Value:Q", title=value_label, scale=alt.Scale(zero=False)),
        color=alt.Color(
            "Portfolio:N",
            scale=alt.Scale(domain=RETURN_SERIES, range=["#FF6F7D", "#F2ECED", "#C6B9BC"]),
            legend=portfolio,
        ),
        strokeDash=alt.StrokeDash(
            "Portfolio:N",
            scale=alt.Scale(domain=RETURN_SERIES, range=[[1, 0], [8, 4], [2, 4]]),
            legend=portfolio,
        ),
        tooltip=["Date:T", "Portfolio:N", alt.Tooltip("Value:Q", title=value_label, format=".3f")],
    )
    st.altair_chart(chart, width="stretch")

st.set_page_config(
    page_title="Retirement Portfolio Backtest",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.html("""
    <style>
    .portfolio-cover {
        position: relative; overflow: hidden; isolation: isolate;
        padding: clamp(1.6rem, 5vw, 3.8rem);
        border: 1px solid #6F3943; border-radius: 1.25rem;
        background:
            radial-gradient(ellipse at 92% 18%, #781E36 0%, transparent 57%),
            linear-gradient(130deg, #301821, #140E11 69%);
    }
    .portfolio-cover::after {
        position: absolute; z-index: -1; inset: 0 0 0 45%; content: "";
        background: repeating-radial-gradient(ellipse at 100% 10%,
            transparent 0 23px, #FF9DA62B 24px, transparent 25px 42px);
        mask-image: linear-gradient(90deg, transparent, black);
        pointer-events: none;
    }
    .portfolio-cover .course {
        color: #FF8C96; font-family: monospace; font-size: .82rem;
        letter-spacing: .14em; text-transform: uppercase; margin: 0 0 .7rem;
    }
    .portfolio-cover h1 {
        color: #FFF0F2; font-family: Georgia, serif; font-weight: 500;
        font-size: clamp(2.15rem, 5vw, 4.1rem); line-height: 1.05;
        max-width: 13em; padding: 0; margin: 0 0 .9rem;
    }
    .portfolio-cover .summary { color: #E6CFD3; max-width: 32rem; margin: 0; }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #301921, #20161B);
        border-color: #60343E; border-radius: .9rem;
    }
    [data-testid="stMetricValue"] { color: #FF8C96; font-variant-numeric: tabular-nums; }
    [data-testid="stSidebar"] button[kind="secondary"] { border-color: #BE5E70; }
    [data-testid="stTabs"] [role="tab"] { font-weight: 650; }
    </style>
    <section class="portfolio-cover" aria-labelledby="portfolio-title">
        <p class="course">2270 Financial Modeling</p>
        <h1 id="portfolio-title">Retirement Portfolio Backtest</h1>
        <p class="summary">Explore how much to allocate to equities and bonds
            for a 20-year retirement savings strategy.</p>
    </section>
""")

with st.sidebar:
    st.header("Scenario")
    if EQUITY_TARGET_KEY not in st.session_state:
        st.session_state[EQUITY_TARGET_KEY] = BASE_EQUITY_PERCENT

    def select_target(weight: int) -> None:
        st.session_state[EQUITY_TARGET_KEY] = weight

    equity_percent = st.slider("Strategy equity target (%)", 0, 100, key=EQUITY_TARGET_KEY)
    st.button(
        "Reset to 70/30", width="stretch",
        on_click=select_target, args=(BASE_EQUITY_PERCENT,),
    )
    st.button(
        "Try 60/40", type="tertiary", width="stretch",
        on_click=select_target, args=(BENCHMARK_EQUITY_PERCENT,),
        help="Match the benchmark's target weights. Its backtest rules may differ.",
    )

bond_percent = 100 - equity_percent
strategy_equity, strategy_bonds, benchmark = st.columns(3)
strategy_equity.metric("Strategy equity target", f"{equity_percent}%", border=True)
strategy_bonds.metric("Strategy bond target", f"{bond_percent}%", border=True)
benchmark.metric(
    "Benchmark equity / bonds",
    f"{BENCHMARK_EQUITY_PERCENT}% / {100 - BENCHMARK_EQUITY_PERCENT}%",
    border=True,
)

allocation_tab, results_tab, assumptions_tab = st.tabs(
    ["Allocation", "Backtest results", "Assumptions"]
)

benchmark_weight = BENCHMARK_EQUITY_PERCENT / 100
data_error = None
with st.spinner("Loading monthly market data…", show_time=True):
    try:
        result = run_scenario(equity_percent / 100, benchmark_weight)
    except BacktestDataError as error:
        result = None
        data_error = str(error)

with allocation_tab:
    st.header("Target allocation")
    allocations = pd.DataFrame(
        {
            "Portfolio": ["Selected scenario", "Base strategy", "Benchmark"],
            "Equity": [equity_percent, BASE_EQUITY_PERCENT, BENCHMARK_EQUITY_PERCENT],
            "Bonds": [bond_percent, 100 - BASE_EQUITY_PERCENT, 100 - BENCHMARK_EQUITY_PERCENT],
        }
    ).set_index("Portfolio")
    st.bar_chart(
        allocations,
        x_label="Weight (%)",
        color=ASSET_COLORS,
        stack=True,
        horizontal=True,
        height=225,
    )
    st.caption("Target weights by asset class. Actual holdings can drift between rebalances.")
    with st.expander("Compare exact weights"):
        st.dataframe(
            allocations,
            width="stretch",
            column_config={
                asset: st.column_config.ProgressColumn(
                    asset, min_value=0, max_value=100, format="%d%%"
                )
                for asset in allocations.columns
            },
        )
    st.subheader("Portfolio holdings")
    for column, ticker, description in zip(
        st.columns(3),
        ("IVV", "VEU", "AGG"),
        ("US equities", "International equities excluding the US", "US investment-grade bonds"),
    ):
        with column.container(border=True):
            st.markdown(f"**{ticker}**")
            st.caption(description)

with results_tab:
    st.header("Cumulative performance")
    if result is None:
        st.warning(f"{data_error} Try again later.")
        st.caption("Strategy and benchmark curves will appear here, each starting at 1.")
    else:
        performance = result.performance
        if equity_percent != BASE_EQUITY_PERCENT and st.checkbox("Include the 70/30 base strategy"):
            base_result = run_scenario(BASE_EQUITY_PERCENT / 100, benchmark_weight)
            if base_result is not None and performance.index.equals(base_result.performance.index):
                performance = performance.assign(
                    **{"Base strategy (70/30)": base_result.performance["Strategy"]}
                )
            else:
                st.warning("The base comparison requires results for the same dates.")
        show_return_chart(performance, "Growth of 1")

        with st.expander("Drawdown from the previous peak"):
            drawdown = (performance.div(performance.cummax()) - 1) * 100
            show_return_chart(drawdown, "Drawdown (%)")
            st.caption("Each series is measured relative to its highest value up to that date.")

        with st.expander("Growth relative to the benchmark"):
            comparison = performance.drop(columns="Benchmark")
            benchmark_growth = performance["Benchmark"].where(performance["Benchmark"] > 0)
            relative_growth = (comparison.div(benchmark_growth, axis="index") - 1) * 100
            st.line_chart(
                relative_growth, x_label="Date", y_label="Relative growth (%)",
                color=["#FF6F7D", "#C6B9BC"][:len(relative_growth.columns)],
            )
            st.caption("Zero means equal cumulative growth. Positive values mean the scenario is ahead of the benchmark.")

    st.header("Performance measures")
    if result is None:
        portfolio_metrics = pd.DataFrame(
            [
                ("Annualized average return", "Pending", "Pending"),
                ("Annualized volatility", "Pending", "Pending"),
                ("Sharpe ratio", "Pending", "Pending"),
            ],
            columns=["Measure", "Strategy", "Benchmark"],
        ).set_index("Measure")
        relative_metrics = pd.DataFrame(
            [("Annualized alpha", "Pending"), ("Beta", "Pending"),
             ("Information ratio", "Pending")],
            columns=["Relative measure", "Strategy vs. benchmark"],
        ).set_index("Relative measure")
    else:
        portfolio_metrics = result.portfolio_metrics
        relative_metrics = result.relative_metrics

    portfolio_panel, relative_panel = st.columns(2)
    with portfolio_panel.container(border=True):
        st.subheader("Strategy and benchmark")
        st.dataframe(portfolio_metrics, width="stretch")
    with relative_panel.container(border=True):
        st.subheader("Relative measures")
        st.dataframe(relative_metrics, width="stretch")

    with st.expander("How to read the metrics"):
        st.markdown(
            """
            - **Annualized average return** shows the average return expressed per year.
            - **Annualized volatility** measures how much returns vary on an annual scale.
            - **Sharpe ratio** measures excess return above the risk-free rate per unit of total volatility.
            - **Alpha** estimates the return beyond what the strategy's benchmark exposure explains.
            - **Beta** measures sensitivity to the benchmark and is reported without annualization.
            - **Information ratio** measures active return per unit of tracking error.
            """
        )

with assumptions_tab:
    st.header("Backtest assumptions")
    if result is None:
        st.caption("The effective sample and assumptions will appear when the market data is available.")
        st.table(pd.DataFrame(
            [
                ("Sample dates and frequency", "To be confirmed"),
                ("Backtest currency", "To be confirmed"),
                ("Monthly contribution", "Amount and timing to be confirmed"),
                ("Initial IVV / VEU split", "2007 market caps proposed. Exact weights pending."),
                ("Rebalancing", "Semiannual equity / bond rebalancing proposed"),
                ("Transaction costs", "€1 per trading date and 0.05% spread proposed"),
                ("Benchmark rules", "60% equity / 40% bonds. Detailed rules pending."),
            ],
            columns=["Assumption", "Status"],
        ).set_index("Assumption"))
    else:
        st.table(pd.Series(result.assumptions, name="Applied value").to_frame())
