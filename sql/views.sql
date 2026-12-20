-- 1. Performance summary: one row per asset
CREATE OR REPLACE VIEW analytics.v_performance_summary AS
WITH bounds AS (
    SELECT asset_id,
           MIN(price_date)         AS first_date,
           MAX(price_date)         AS last_date,
           STDDEV_SAMP(log_return) AS daily_vol,
           MIN(daily_return)       AS worst_day,
           MAX(daily_return)       AS best_day
    FROM analytics.fact_price
    GROUP BY asset_id
)
SELECT d.asset_name,
       d.asset_class,
       b.first_date,
       b.last_date,
       ROUND((b.last_date - b.first_date) / 365.25, 1) AS years,
       p2.adj_close / p1.adj_close - 1                 AS cumulative_return,
       POWER(p2.adj_close / p1.adj_close,
             CAST(365.25 / (b.last_date - b.first_date) AS DOUBLE PRECISION)) - 1
                                                       AS cagr,
       b.daily_vol * SQRT(CASE WHEN d.asset_class = 'Crypto'
                               THEN 365 ELSE 252 END)  AS annual_volatility,
       b.worst_day,
       b.best_day
FROM bounds b
JOIN analytics.dim_asset  d  ON d.asset_id = b.asset_id
JOIN analytics.fact_price p1 ON p1.asset_id = b.asset_id
                            AND p1.price_date = b.first_date
JOIN analytics.fact_price p2 ON p2.asset_id = b.asset_id
                            AND p2.price_date = b.last_date;


-- 2. Rolling 30-day volatility, annualized
CREATE OR REPLACE VIEW analytics.v_rolling_volatility AS
SELECT d.asset_name,
       f.price_date,
       CASE WHEN COUNT(f.log_return) OVER w = 30
            THEN STDDEV_SAMP(f.log_return) OVER w
                 * SQRT(CASE WHEN d.asset_class = 'Crypto'
                             THEN 365 ELSE 252 END)
       END AS vol_30d
FROM analytics.fact_price f
JOIN analytics.dim_asset d ON d.asset_id = f.asset_id
WINDOW w AS (PARTITION BY f.asset_id
             ORDER BY f.price_date
             ROWS BETWEEN 29 PRECEDING AND CURRENT ROW);


-- 3. Drawdown from the previous peak, every day
CREATE OR REPLACE VIEW analytics.v_drawdown AS
WITH running AS (
    SELECT asset_id,
           price_date,
           adj_close,
           MAX(adj_close) OVER (PARTITION BY asset_id
                                ORDER BY price_date
                                ROWS BETWEEN UNBOUNDED PRECEDING
                                         AND CURRENT ROW) AS running_peak
    FROM analytics.fact_price
)
SELECT d.asset_name,
       r.price_date,
       r.adj_close,
       r.running_peak,
       r.adj_close / r.running_peak - 1 AS drawdown
FROM running r
JOIN analytics.dim_asset d ON d.asset_id = r.asset_id;


-- 4. Worst drawdown per asset
CREATE OR REPLACE VIEW analytics.v_max_drawdown AS
SELECT DISTINCT ON (asset_name)
       asset_name,
       price_date AS trough_date,
       drawdown   AS max_drawdown
FROM analytics.v_drawdown
ORDER BY asset_name, drawdown ASC;


-- 5. Calendar year returns (the current year is year to date)
CREATE OR REPLACE VIEW analytics.v_yearly_returns AS
WITH year_end AS (
    SELECT DISTINCT ON (asset_id, EXTRACT(YEAR FROM price_date))
           asset_id,
           CAST(EXTRACT(YEAR FROM price_date) AS INT) AS year,
           adj_close
    FROM analytics.fact_price
    ORDER BY asset_id, EXTRACT(YEAR FROM price_date), price_date DESC
)
SELECT d.asset_name,
       y.year,
       y.adj_close AS year_end_price,
       y.adj_close / LAG(y.adj_close) OVER (PARTITION BY y.asset_id
                                            ORDER BY y.year) - 1
           AS yearly_return
FROM year_end y
JOIN analytics.dim_asset d ON d.asset_id = y.asset_id;


-- 6. Correlation between every pair of assets
CREATE OR REPLACE VIEW analytics.v_correlation AS
SELECT 'Full history' AS period,
       a.asset_name   AS asset_1,
       b.asset_name   AS asset_2,
       COUNT(*)       AS common_days,
       CORR(x.log_return, y.log_return) AS correlation
FROM analytics.fact_price x
JOIN analytics.fact_price y ON x.price_date = y.price_date
                           AND x.asset_id < y.asset_id
JOIN analytics.dim_asset a ON a.asset_id = x.asset_id
JOIN analytics.dim_asset b ON b.asset_id = y.asset_id
GROUP BY a.asset_name, b.asset_name
UNION ALL
SELECT 'Last 3 years',
       a.asset_name,
       b.asset_name,
       COUNT(*),
       CORR(x.log_return, y.log_return)
FROM analytics.fact_price x
JOIN analytics.fact_price y ON x.price_date = y.price_date
                           AND x.asset_id < y.asset_id
JOIN analytics.dim_asset a ON a.asset_id = x.asset_id
JOIN analytics.dim_asset b ON b.asset_id = y.asset_id
WHERE x.price_date >= CURRENT_DATE - INTERVAL '3 years'
GROUP BY a.asset_name, b.asset_name;


-- 7. Yield curve, one row per day, with the 10Y minus 2Y spread
CREATE OR REPLACE VIEW analytics.v_yield_curve AS
SELECT t.*,
       t.spread_10y_2y < 0 AS is_inverted
FROM (
    SELECT yield_date,
           MAX(CASE WHEN series = 'Yield_3M'  THEN yield_pct END) AS y_3m,
           MAX(CASE WHEN series = 'Yield_2Y'  THEN yield_pct END) AS y_2y,
           MAX(CASE WHEN series = 'Yield_5Y'  THEN yield_pct END) AS y_5y,
           MAX(CASE WHEN series = 'Yield_10Y' THEN yield_pct END) AS y_10y,
           MAX(CASE WHEN series = 'Yield_30Y' THEN yield_pct END) AS y_30y,
           MAX(CASE WHEN series = 'Yield_10Y' THEN yield_pct END)
         - MAX(CASE WHEN series = 'Yield_2Y'  THEN yield_pct END)
               AS spread_10y_2y
    FROM analytics.fact_yield
    GROUP BY yield_date
) t
WHERE t.y_10y IS NOT NULL AND t.y_2y IS NOT NULL;


-- 8. Returns during three market crises (peak to trough of the S&P 500)
CREATE OR REPLACE VIEW analytics.v_crisis_returns AS
WITH windows (crisis, start_date, end_date) AS (
    VALUES ('2008 Financial Crisis', DATE '2007-10-09', DATE '2009-03-09'),
           ('2020 COVID Crash',      DATE '2020-02-19', DATE '2020-03-23'),
           ('2022 Rate Shock',       DATE '2022-01-03', DATE '2022-10-12')
)
SELECT w.crisis,
       d.asset_name,
       s.adj_close                  AS start_price,
       e.adj_close                  AS end_price,
       e.adj_close / s.adj_close - 1 AS total_return
FROM windows w
CROSS JOIN analytics.dim_asset d
JOIN LATERAL (
    SELECT f.adj_close
    FROM analytics.fact_price f
    WHERE f.asset_id = d.asset_id AND f.price_date <= w.start_date
    ORDER BY f.price_date DESC
    LIMIT 1
) s ON TRUE
JOIN LATERAL (
    SELECT f.adj_close
    FROM analytics.fact_price f
    WHERE f.asset_id = d.asset_id AND f.price_date <= w.end_date
    ORDER BY f.price_date DESC
    LIMIT 1
) e ON TRUE;

-- 9. Dashboard view: six core assets, common start, stock-market calendar
CREATE OR REPLACE VIEW analytics.v_dashboard_daily AS
WITH core AS (
    SELECT asset_id, asset_name
    FROM analytics.dim_asset
    WHERE asset_name IN ('Gold', 'Silver', 'SP500', 'Nasdaq100',
                         'Bitcoin', 'Treasury_7-10Y_ETF')
),
first_dates AS (
    SELECT f.asset_id, MIN(f.price_date) AS first_date
    FROM analytics.fact_price f
    JOIN core c ON c.asset_id = f.asset_id
    GROUP BY f.asset_id
),
common_start AS (
    SELECT MAX(first_date) AS start_date FROM first_dates
),
trading_days AS (
    SELECT f.price_date
    FROM analytics.fact_price f
    JOIN analytics.dim_asset d ON d.asset_id = f.asset_id
    CROSS JOIN common_start s
    WHERE d.asset_name = 'SP500' AND f.price_date >= s.start_date
),
base AS (
    SELECT c.asset_name, f.price_date, f.adj_close
    FROM analytics.fact_price f
    JOIN core c ON c.asset_id = f.asset_id
    JOIN trading_days t ON t.price_date = f.price_date
),
calc AS (
    SELECT asset_name,
           price_date,
           adj_close,
           FIRST_VALUE(adj_close) OVER w         AS first_price,
           MAX(adj_close) OVER w                 AS running_peak,
           LN(adj_close / LAG(adj_close) OVER w) AS log_return
    FROM base
    WINDOW w AS (PARTITION BY asset_name ORDER BY price_date)
)
SELECT asset_name,
       price_date,
       adj_close,
       adj_close / first_price * 100 AS rebased_100,
       adj_close / first_price - 1   AS cum_return,
       adj_close / running_peak - 1  AS drawdown,
       log_return,
       CASE WHEN COUNT(log_return) OVER w30 = 30
            THEN STDDEV_SAMP(log_return) OVER w30 * SQRT(252)
       END AS vol_30d,
       CASE WHEN COUNT(log_return) OVER w90 = 90
            THEN AVG(log_return) OVER w90
                 / NULLIF(STDDEV_SAMP(log_return) OVER w90, 0) * SQRT(252)
       END AS sharpe_90d
FROM calc
WINDOW w30 AS (PARTITION BY asset_name ORDER BY price_date
               ROWS BETWEEN 29 PRECEDING AND CURRENT ROW),
       w90 AS (PARTITION BY asset_name ORDER BY price_date
               ROWS BETWEEN 89 PRECEDING AND CURRENT ROW);