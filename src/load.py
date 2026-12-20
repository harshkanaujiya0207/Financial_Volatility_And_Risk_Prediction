import pandas as pd
from sqlalchemy import text

from db import get_engine

DIR = 'data/processed'

ASSET_CLASS = {
    'Gold': 'Commodity',
    'Silver': 'Commodity',
    'SP500': 'Equity Index',
    'Nasdaq100': 'Equity Index',
    'Bitcoin': 'Crypto',
    'Treasury_1-3Y_ETF': 'Fixed Income',
    'Treasury_7-10Y_ETF': 'Fixed Income',
    'Treasury_20Y+_ETF': 'Fixed Income',
}

prices = pd.read_csv(f'{DIR}/prices_clean.csv', parse_dates=['date'])
yields = pd.read_csv(f'{DIR}/yields_clean.csv', parse_dates=['date'])
dictionary = pd.read_csv('docs/data_dictionary.csv')
dictionary['asset_class'] = dictionary['asset'].map(ASSET_CLASS)
dictionary = dictionary.rename(columns={'asset': 'asset_name'})
dim_rows = dictionary[['asset_name', 'ticker', 'asset_class', 'source',
                       'unit', 'currency', 'price_type', 'notes']]

with open('sql/schema.sql') as f:
    schema_sql = f.read()

engine = get_engine()

with engine.begin() as conn:
    # 1. Create the tables if they do not exist yet
    conn.execute(text(schema_sql))
    print('Tables ready.')

    # 2. Copy the cleaned files into staging
    prices.to_sql('prices_clean', conn, schema='staging',
                  if_exists='replace', index=False, chunksize=10000)
    yields.to_sql('yields_clean', conn, schema='staging',
                  if_exists='replace', index=False, chunksize=10000)
    print('Staging loaded.')

    # 3. Asset list (insert new, update existing)
    conn.execute(text("""
        INSERT INTO analytics.dim_asset
            (asset_name, ticker, asset_class, source, unit, currency,
             price_type, notes)
        VALUES
            (:asset_name, :ticker, :asset_class, :source, :unit, :currency,
             :price_type, :notes)
        ON CONFLICT (asset_name) DO UPDATE SET
            ticker = EXCLUDED.ticker,
            asset_class = EXCLUDED.asset_class,
            source = EXCLUDED.source,
            unit = EXCLUDED.unit,
            currency = EXCLUDED.currency,
            price_type = EXCLUDED.price_type,
            notes = EXCLUDED.notes
    """), dim_rows.to_dict('records'))

    # 4. Prices into the final table
    conn.execute(text("""
        INSERT INTO analytics.fact_price
            (price_date, asset_id, open, high, low, close, adj_close, volume,
             daily_return, log_return, is_outlier)
        SELECT CAST(s."date" AS DATE), d.asset_id, s.open, s.high, s.low,
               s.close, s.adj_close, s.volume, s.daily_return, s.log_return,
               s.is_outlier
        FROM staging.prices_clean s
        JOIN analytics.dim_asset d ON d.asset_name = s.asset
        ON CONFLICT (price_date, asset_id) DO UPDATE SET
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            adj_close = EXCLUDED.adj_close,
            volume = EXCLUDED.volume,
            daily_return = EXCLUDED.daily_return,
            log_return = EXCLUDED.log_return,
            is_outlier = EXCLUDED.is_outlier
    """))

    # 5. Yields into the final table
    conn.execute(text("""
        INSERT INTO analytics.fact_yield (yield_date, series, yield_pct)
        SELECT CAST("date" AS DATE), series, yield_pct
        FROM staging.yields_clean
        ON CONFLICT (yield_date, series) DO UPDATE SET
            yield_pct = EXCLUDED.yield_pct
    """))
    print('Analytics tables loaded.')

    # 6. Reconciliation: database counts must match the files
    n_prices = conn.execute(
        text('SELECT COUNT(*) FROM analytics.fact_price')).scalar()
    n_yields = conn.execute(
        text('SELECT COUNT(*) FROM analytics.fact_yield')).scalar()
    n_assets = conn.execute(
        text('SELECT COUNT(*) FROM analytics.dim_asset')).scalar()

print()
print('RECONCILIATION')
print('assets  in database:', n_assets, ' expected:', len(dim_rows))
print('prices  in database:', n_prices, ' expected:', len(prices))
print('yields  in database:', n_yields, ' expected:', len(yields))

if (n_prices, n_yields, n_assets) == (len(prices), len(yields), len(dim_rows)):
    print('RECONCILIATION PASSED')
else:
    print('RECONCILIATION FAILED: counts do not match, do not continue.')