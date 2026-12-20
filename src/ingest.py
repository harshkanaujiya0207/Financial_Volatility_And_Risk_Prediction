import logging
import os

import pandas as pd

from config import ASSETS

RAW_DIR = 'data/raw'
OUT_DIR = 'data/processed'
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs('logs', exist_ok=True)

logging.basicConfig(
    filename='logs/ingest.log',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
)

YIELD_NAMES = ['Yield_3M', 'Yield_2Y', 'Yield_5Y', 'Yield_10Y', 'Yield_30Y']


def read_price_file(name):
    df = pd.read_csv(f'{RAW_DIR}/{name}_raw.csv')
    # 'Adj Close' becomes 'adj_close', 'Date' becomes 'date', and so on
    df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]
    df['date'] = pd.to_datetime(df['date'])
    df['asset'] = name
    df['source'] = 'Yahoo Finance'
    logging.info('Read %s: %s rows', name, len(df))
    return df[['date', 'asset', 'open', 'high', 'low', 'close',
               'adj_close', 'volume', 'source']]


def read_yield_file(name):
    df = pd.read_csv(f'{RAW_DIR}/{name}_raw.csv')
    df.columns = ['date', 'yield_pct']
    df['date'] = pd.to_datetime(df['date'])
    df['series'] = name
    logging.info('Read %s: %s rows', name, len(df))
    return df[['date', 'series', 'yield_pct']]


prices = pd.concat([read_price_file(n) for n in ASSETS], ignore_index=True)
prices = prices.sort_values(['asset', 'date']).reset_index(drop=True)

yields = pd.concat([read_yield_file(n) for n in YIELD_NAMES],
                   ignore_index=True)
yields = yields.sort_values(['series', 'date']).reset_index(drop=True)

prices.to_csv(f'{OUT_DIR}/prices_ingested.csv', index=False)
yields.to_csv(f'{OUT_DIR}/yields_ingested.csv', index=False)
logging.info('Saved prices (%s rows) and yields (%s rows)',
             len(prices), len(yields))

pd.set_option('display.width', 200)

print('PRICES SUMMARY')
print(prices.groupby('asset').agg(
    rows=('date', 'count'),
    first_date=('date', 'min'),
    last_date=('date', 'max'),
    missing_close=('close', lambda s: s.isna().sum()),
))

print()
print('YIELDS SUMMARY')
print(yields.groupby('series').agg(
    rows=('date', 'count'),
    first_date=('date', 'min'),
    last_date=('date', 'max'),
    missing_values=('yield_pct', lambda s: s.isna().sum()),
))