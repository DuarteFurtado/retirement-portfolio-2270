# Retirement Portfolio Backtest

[Open the live Streamlit app](https://retirement-portfolio-2270.streamlit.app/)

This public source release accompanies the 2270 Financial Modeling group project. The app compares an adjustable retirement portfolio allocation with a fixed 60/40 benchmark using the group's monthly backtest in euros. Market data is downloaded from Yahoo Finance and FRED.

## Run locally

Use Python 3.12 and run these commands from the repository root:

```text
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m streamlit run streamlit_app.py
```

On macOS or Linux, replace `.venv/Scripts/python` with `.venv/bin/python`. Open the local URL shown in the terminal. The market data downloads require an internet connection.

## Source files

- `streamlit_app.py` implements the dashboard.
- `notebook_adapter.py` downloads inputs and prepares the backtest results for display.
- `portfolio_model.py` contains the backtest and performance calculations from the group notebook.
- `.streamlit/config.toml` defines the app theme.
