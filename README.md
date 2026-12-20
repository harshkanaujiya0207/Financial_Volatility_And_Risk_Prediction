<div align="center">

# 📈 Financial Volatility And Risk Prediction

**Can we predict how volatile gold, silver, stocks, Bitcoin and bonds will be next week? A data pipeline, SQL warehouse, machine-learning model and Power BI dashboard covering 6 asset classes and 12 years of daily data.**

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Warehouse-4169E1?logo=postgresql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![pandas](https://img.shields.io/badge/pandas-Data%20Analysis-150458?logo=pandas&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-Modeling-F7931E?logo=scikitlearn&logoColor=white)
![Jupyter](https://img.shields.io/badge/Jupyter-Notebook-F37626?logo=jupyter&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

</div>

---

## 📌 Overview

Volatility measures how violently a price moves. It drives risk limits, position sizing and option pricing. This project downloads market data, cleans and validates it, stores it in a PostgreSQL star schema and builds features with a built-in leakage test. It then explores the data, trains models to predict each asset's **volatility over the next 5 trading days**, and tests them on a strictly chronological hold-out period. The results are summarized in a Power BI dashboard, and every finding below ends with an action.

## 🖥️ Power BI dashboard

![Power BI executive overview](<docs/figures/00_powerbi_dashboard.png>)

A one-page executive overview built from the same data. It shows a performance table (period return, CAGR, volatility, Sharpe ratio, maximum and current drawdown), a performance ranking, growth of 100 invested on a log scale, and the volatility forecast against each asset's one-year average. It can be filtered by asset and by date.

- Bitcoin leads on return (17,465%) but with the deepest drawdown (-83%).
- Silver is still **54.6% below its peak** and Gold 23.4% below, while the S&P 500 is only 1.6% below.
- Prices are adjusted closes. The S&P 500 and Nasdaq-100 are price indexes, so dividends are not included.
- Data as of 4 November 2026.

## 📊 Headline numbers

| Assets | Data period | Test period | Best model | Error (MAE) | Baseline error | Improvement |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **6** | **2014-09 to 2026-11** | **2024-07 to 2026-10** | **Random Forest** | **7.78** | **9.43** | **17.5% lower** |

Errors are in annualized volatility percentage points. The baseline assumes next week looks like the last 21 days.

---

## Business problem

A risk team needs to know how much each asset is likely to move, and whether that can be predicted:

1. Which assets grew most, and at what risk?
2. Which assets move together, and which diversify?
3. How deep were the worst losses?
4. How does volatility change over time?
5. Are returns normally distributed, and can prices be modeled directly?
6. Can a model predict next week's volatility better than simple rules?
7. What drives the predictions?
8. Can the model flag high-risk weeks?
9. What does the latest forecast say?

## Key results at a glance

| Metric | Result |
|---|---|
| Assets and rows | 6 assets, 17,118 asset-day rows (2014-09-17 to 2026-11-04) |
| Best growth | Bitcoin: 100 became about 17,565 (CAGR 53%), but with 65% volatility and an 83% drawdown |
| Best traditional asset | Nasdaq-100: 100 became 701 (CAGR 17.4%, volatility 22%) |
| Diversifiers | Gold (0.05) and Treasuries (-0.15) against the S&P 500 |
| Fat tails | Excess kurtosis of 15.0 for the S&P 500 and 19.7 for Silver |
| Best model | Random Forest: MAE 7.78 against 9.43 for the 21-day baseline (17.5% lower) |
| Main driver | Recent volatility (63-day and 21-day) |
| High-risk week classifier | 81% accuracy, 76% precision, 51% recall |

## Dataset

| Source | Content | Coverage |
|---|---|---|
| Yahoo Finance (`yfinance`) | Daily prices for 8 instruments: Gold, Silver, S&P 500, Nasdaq-100, Bitcoin and three Treasury ETFs (1-3Y, 7-10Y, 20Y+) | Up to 1927 for the S&P 500; 2014 for Bitcoin |
| FRED | US Treasury yields: 3M, 2Y, 5Y, 10Y, 30Y | Daily |

Modeling uses six core assets (Gold, Silver, S&P 500, Nasdaq-100, Bitcoin, Treasury 7-10Y ETF) over their common period. Raw data is not stored in this repository. Run the extraction scripts to rebuild it.

## Data pipeline

```
Yahoo Finance + FRED
   ↓
extract_yahoo.py / extract_fred.py     →  data/raw/*.csv
   ↓
ingest.py → clean.py → validate.py     →  data/processed/*.csv + reports
   ↓
load.py → run_views.py                 →  PostgreSQL star schema + 9 views
   ↓
features.py                            →  21 features per asset-day + leakage test
   ↓
notebooks/01_eda.ipynb  →  notebooks/02_modeling.ipynb  →  Power BI dashboard
```

**Cleaning**

| Issue | Rows | Action |
|---|---:|---|
| Zero volume | 6,660 | Set to blank |
| Blank (holiday) yield rows | 3,034 | Removed |
| Daily moves above 20% | 6 | Flagged and kept |
| Duplicates, missing closes, zero or negative closes | 0 | No action needed |

**Validation:** all hard checks passed (duplicates, blanks, non-positive prices, future dates). The warnings are recorded in `docs/validation_report.csv` rather than hidden: 533 rows where the close sits slightly outside the high-low range, 2 daily moves above 30%, 1 row with the high below the low, and 1 gap longer than 10 days.

**Warehouse:** a star schema (`dim_asset`, `fact_price`, `fact_yield`) with 9 analytical views, including rolling volatility, drawdown, maximum drawdown, yearly returns, correlation, yield curve and crisis returns.

## Approach

1. **Explore:** growth, rolling volatility, drawdowns, correlations, calendar-year returns, risk statistics and a stationarity test.
2. **Build 21 features:** returns over 1, 5, 21 and 63 days; volatility over 5, 21 and 63 days and their ratio; distance from the 50- and 200-day averages; RSI; drawdown; S&P 500 return and volatility; 10Y and 2Y yields, the yield spread and the 5-day yield change; day of week and month.
3. **Check for leakage:** rebuild the features from truncated data and stop if any value changes.
4. **Split by time:** hold out the last 570 trading days of each asset (2024-07-23 to 2026-10-28). Nothing is shuffled.
5. **Model:** Ridge, Random Forest and Gradient Boosting trained on log-volatility, compared with three baselines.
6. **Forecast:** refit on all history and predict the next 5 days for each asset.

**Definitions used**

| Term | Definition |
|---|---|
| Volatility | Annualized standard deviation of daily returns (252 trading days) |
| Target | Annualized realized volatility over the next 5 trading days |
| Drawdown | Fall from the previous peak |
| MAE / RMSE | Average error in volatility percentage points. RMSE is computed per asset and then averaged, so Bitcoin and Silver do not dominate |
| Baselines | Last 5-day volatility, last 21-day volatility, and the training-period average |

---

## Findings and recommendations

### Q1. Which assets grew most, and at what risk?
**Bitcoin** turned 100 into about **17,565** (CAGR 53%), but with **65%** volatility and an **83%** maximum drawdown. Its start date, close to its early lows, flatters this number. The best traditional asset is the **Nasdaq-100**: 100 became 701 (CAGR 17.4%) with 22% volatility. On a risk-adjusted basis (Sharpe ratio with a 0% risk-free rate), Bitcoin (0.81) and the Nasdaq-100 (0.79) lead, and Silver (0.26) and Treasuries (0.20) trail.

| Asset | CAGR | Volatility | Sharpe | Max drawdown | Worst day |
|---|---:|---:|---:|---:|---:|
| Bitcoin | 53.1% | 65.4% | 0.81 | -83.0% | -37.2% |
| Nasdaq-100 | 17.4% | 22.0% | 0.79 | -35.6% | -12.2% |
| S&P 500 | 11.7% | 17.5% | 0.67 | -33.9% | -12.0% |
| Gold | 10.3% | 16.8% | 0.61 | -26.7% | -10.8% |
| Silver | 8.9% | 33.5% | 0.26 | -57.3% | -31.4% |
| Treasury 7-10Y ETF | 1.3% | 6.5% | 0.20 | -23.9% | -2.5% |

**Figure 1.** Growth of 100 invested in each asset since 2014 (log scale).

![Growth of 100 invested](<docs/figures/01_rebased_growth.png>)

Calendar-year returns show how uneven this growth was. Bitcoin gained 1,369% in 2017 and then lost 74% in 2018 and 64% in 2022. Silver rose 142% in 2025 but is down 26% in 2026 so far. In 2022 the Nasdaq-100 fell 33%, the S&P 500 19% and the Treasury ETF 15%, so bonds did not protect that year.

**Figure 2.** Calendar-year returns (%) by asset.

![Annual returns](<docs/figures/05_annual_returns.png>)

**Action:** judge assets by risk-adjusted return, not growth alone, and treat Bitcoin's headline return as dependent on its start date.

### Q2. Which assets move together, and which diversify?
**Gold** has almost no link with the S&P 500 (**0.05**), and the **Treasury ETF** is slightly negative against it (**-0.15**). The S&P 500 and Nasdaq-100 are **0.93** correlated, so holding both adds little diversification. Gold and Silver move together (0.78). Bitcoin is only weakly tied to equities (0.23 to 0.24).

**Figure 3.** Correlation of daily returns.

![Correlation heatmap](<docs/figures/04_correlation.png>)

**Action:** do not count the S&P 500 and Nasdaq-100 as separate bets, and use Gold and Treasuries when the goal is to diversify.

### Q3. How deep were the worst losses?
Drawdowns differ greatly. **Bitcoin** fell 83% in 2018-2019 and about 77% again in 2022. **Silver** fell 57% and is **still about 55% below its peak**. The **S&P 500** lost 34% in the 2020 crash and the **Nasdaq-100** 36% in 2022. The **Treasury ETF** is the surprise: it lost 24% and still has not recovered, sitting about 13% below its peak.

**Figure 4.** Drawdown from the previous peak for each asset.

![Drawdowns](<docs/figures/03_drawdowns.png>)

**Action:** do not treat Treasuries as drawdown-proof, and set risk limits on drawdown as well as volatility.

### Q4. How does volatility change over time?
Volatility is not constant. **Bitcoin** swings between about 30% and 100%, and peaked near **200%** in early 2020. **Silver** spiked to about **150%** in early 2026. The S&P 500 and Gold mostly stay between 10% and 25%, and the Treasury ETF stays near 5%. High-volatility periods tend to **cluster**: the correlation between the last 21-day volatility and next week's volatility is 0.59 for the S&P 500, 0.57 for the Nasdaq-100, 0.54 for Silver, 0.52 for the Treasury ETF, 0.46 for Gold and 0.34 for Bitcoin.

**Figure 5.** Rolling 30-day volatility, annualized.

![Rolling volatility](<docs/figures/02_rolling_volatility.png>)

**Action:** recent volatility is a useful starting point for forecasting risk, which is why the models below rely on it.

### Q5. Are returns normally distributed, and can prices be modeled directly?
No to both. Returns have **fat tails**: excess kurtosis is **15.0** for the S&P 500 and **19.7** for Silver, so extreme days are far more common than a normal curve predicts. Prices are not stationary: S&P 500 prices fail the ADF test (p = 0.997) while returns pass (p < 0.001). The models therefore predict volatility, not prices.

| Asset | Worst day | Best day | 1-day 95% VaR | Excess kurtosis |
|---|---:|---:|---:|---:|
| Bitcoin | -37.2% | +25.3% | -6.0% | 6.8 |
| Silver | -31.4% | +14.0% | -3.1% | 19.7 |
| S&P 500 | -12.0% | +9.5% | -1.6% | 15.0 |
| Nasdaq-100 | -12.2% | +12.0% | -2.2% | 7.5 |
| Gold | -10.8% | +6.1% | -1.6% | 6.7 |
| Treasury 7-10Y ETF | -2.5% | +2.6% | -0.7% | 3.0 |

**Action:** avoid risk estimates that assume a normal distribution, and model returns or volatility rather than prices.

### Q6. Can a model predict next week's volatility better than simple rules?
Yes. The **Random Forest** has the lowest error: MAE **7.78** against **9.43** for the 21-day baseline, which is **17.5% lower**. Gradient Boosting (8.07) and Ridge (8.46) also beat every baseline, while the 5-day and training-average baselines are worse than the 21-day one. The Random Forest also beats the 21-day baseline on all six assets.

| Model | MAE | RMSE | MAE vs 21-day baseline |
|---|---:|---:|---:|
| Baseline: last 5-day vol | 10.46 | 16.51 | -10.9% |
| Baseline: last 21-day vol | 9.43 | 14.53 | 0% |
| Baseline: train average | 11.09 | 16.46 | -17.6% |
| Ridge | 8.46 | 13.87 | +10.3% |
| **Random Forest** | **7.78** | **12.69** | **+17.5%** |
| Gradient Boosting | 8.07 | 12.87 | +14.5% |

**Figure 6.** S&P 500: actual next-5-day volatility against the Random Forest prediction and the 21-day baseline, on the test period.

![Actual vs predicted volatility](<docs/figures/06_actual_vs_predicted_vol.png>)

The chart shows the limits too. Neither model reaches the extreme April 2025 spike (actual volatility above 80%), but the Random Forest comes back down quickly afterwards, while the 21-day baseline stays high for weeks.

**Action:** use the Random Forest as the main forecast, keep the 21-day baseline as a benchmark, and expect the model to understate sudden spikes.

### Q7. What drives the predictions?
**Recent volatility dominates.** Shuffling the 63-day or the 21-day volatility raises the model's error by about 0.12 each, while no other feature adds more than about 0.01. The next ones are distance from the 200-day average, the 5-day market return and the 5-day volatility.

**Figure 7.** Top 10 features, measured by how much the model's error increases when each one is shuffled.

![Feature importance](<docs/figures/07_feature_importance.png>)

**Action:** keep the volatility features accurate and up to date, since the forecast depends on them far more than on anything else.

### Q8. Can the model flag high-risk weeks?
Partly. On 3,420 test weeks the Random Forest classifier was right **81%** of the time. It caught **518 of the 1,013** high-risk weeks (**51% recall**), and **76%** of its high-risk warnings were correct (518 of 678). It missed 495 high-risk weeks and raised 160 false alarms.

**Figure 8.** Random Forest high-risk week classification on the test set.

![Confusion matrix](<docs/figures/08_confusion_matrix.png>)

**Action:** use it as an early warning that is usually right when it speaks, but do not rely on it alone, since it misses about half of the high-risk weeks.

### Q9. What does the latest forecast say?
For **2026-11-05 to 2026-11-11**, Gold, Silver and Bitcoin were forecast **below** their one-year average volatility, the S&P 500 was about normal, and the Nasdaq-100 and the Treasury ETF were slightly above. The likely ranges are wide, especially for Bitcoin and Silver.

| Asset | Forecast | Likely range (10th to 90th percentile) | 1-year average |
|---|---:|---:|---:|
| Silver | 39.9% | 27.4% to 72.2% | 60.0% |
| Bitcoin | 34.8% | 18.5% to 61.9% | 41.0% |
| Nasdaq-100 | 20.6% | 11.6% to 36.1% | 19.4% |
| Gold | 19.8% | 11.8% to 36.9% | 26.8% |
| S&P 500 | 11.9% | 7.1% to 19.8% | 12.5% |
| Treasury 7-10Y ETF | 5.1% | 3.0% to 7.1% | 4.8% |

**Figure 9.** Forecast volatility with its likely range, compared with each asset's one-year average.

![Volatility forecast](<docs\figures\01_rebased_growth.png>)

**Action:** read the forecast as a relative risk level against each asset's normal, and give the widest margins to Bitcoin and Silver.

---

## Priority recommendations

1. **Use recent volatility and the Random Forest together.** The model beats the baseline by 17.5%, and recent volatility is what it relies on.
2. **Diversify with Gold and Treasuries,** not with the S&P 500 and Nasdaq-100, which are 0.93 correlated.
3. **Set risk limits on drawdown as well as volatility.** Silver and Treasuries are still far below their peaks.
4. **Avoid normal-distribution risk models,** because returns have fat tails.
5. **Read forecasts as a relative risk signal** and give wider margins to Bitcoin and Silver.

## Next steps

- Evaluate with walk-forward validation over several windows instead of one hold-out period.
- Tune hyperparameters with cross-validation, and add a GARCH model as a statistical benchmark.
- Produce formal prediction intervals (for example quantile or conformal intervals).
- Refresh the data and forecast automatically each week.
- Connect the Power BI dashboard directly to the PostgreSQL views.

## Repository structure

```
financial_instrument_volatility_prediction/
├── data/             # raw and processed data (not tracked in Git)
├── docs/
│   ├── figures/      # charts and dashboard image used in this README
│   └── *.csv         # cleaning, validation and metrics reports
├── logs/             # pipeline logs
├── notebooks/
│   ├── 01_eda.ipynb
│   └── 02_modeling.ipynb
├── sql/
│   ├── schema.sql
│   └── views.sql
├── src/              # extraction, cleaning, loading and feature scripts
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## How to run

1. Install the packages: `pip install -r requirements.txt`
2. Create a PostgreSQL database with three schemas: `raw`, `staging` and `analytics`.
3. Copy `.env.example` to `.env` and fill in `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` and `DB_NAME`. Never commit `.env`.
4. From the project root, run the scripts in order:
   ```bash
   python src/extract_yahoo.py
   python src/extract_fred.py
   python src/ingest.py
   python src/clean.py
   python src/validate.py
   python src/load.py
   python src/run_views.py
   python src/features.py
   ```
5. Open the notebooks in `notebooks/`. `02_modeling.ipynb` only needs `data/processed/features.csv`, so it runs without the database once `features.py` has created that file.

## Limitations

- Results come from a single chronological hold-out period, so the ranking of models may change in other periods.
- Weekly volatility is noisy. Errors stay large for Bitcoin and Silver, so forecasts are a risk signal, not an exact number.
- The forecast range is a rough 10th to 90th percentile band, not a formal confidence interval.
- Bitcoin trades every day while the other assets do not, and the data is aligned to S&P 500 trading days, so some Bitcoin returns cover more than one calendar day.


## Tools

Python, pandas, NumPy, scikit-learn, statsmodels, matplotlib, seaborn, SQLAlchemy, yfinance, PostgreSQL, SQL, Power BI, Jupyter Notebook

## Author

**Harsh Kanaujiya** | [LinkedIn](https://www.linkedin.com/in/harshkanaujiya0207) | [GitHub](https://www.github.com/harshkanaujiya0207) | harshkanaujiya7860@gmail.com
