import logging
import os

import numpy as np
import pandas as pd

DIR = 'data/processed'
os.makedirs('logs', exist_ok=True)

logging.basicConfig(
    filename='logs/clean.log',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
)

report = []


def note(rule, count):
    report.append({'rule': rule, 'rows_affected': int(count)})
    logging.info('%s: %s rows', rule, count)


prices = pd.read_csv(f'{DIR}/prices_ingested.csv', parse_dates=['date'])
yields = pd.read_csv(f'{DIR}/yields_ingested.csv', parse_dates=['date'])

# ---------------- PRICES ----------------
price_cols = ['open', 'high', 'low', 'close', 'adj_close']
for c in price_cols + ['volume']:
    prices[c] = pd.to_numeric(prices[c], errors='coerce')

before = len(prices)
prices = prices.drop_duplicates(subset=['date', 'asset'], keep='last')
note('Prices: duplicate rows removed', before - len(prices))

before = len(prices)
prices = prices.dropna(subset=['close', 'adj_close'])
note('Prices: rows with missing close removed', before - len(prices))

before = len(prices)
prices = prices[(prices['close'] > 0) & (prices['adj_close'] > 0)]
note('Prices: rows with zero or negative close removed', before - len(prices))

for c in ['open', 'high', 'low']:
    prices.loc[prices[c] <= 0, c] = np.nan

zero_volume = (prices['volume'] == 0).sum()
prices.loc[prices['volume'] == 0, 'volume'] = np.nan
note('Prices: zero volume changed to blank', zero_volume)

prices = prices.sort_values(['asset', 'date']).reset_index(drop=True)

grouped = prices.groupby('asset')['adj_close']
prices['daily_return'] = grouped.pct_change(fill_method=None)
prices['log_return'] = np.log(prices['adj_close'] / grouped.shift(1))
prices['is_outlier'] = prices['daily_return'].abs() > 0.20
note('Prices: daily moves over 20 percent flagged (kept)',
     prices['is_outlier'].sum())

# ---------------- YIELDS ----------------
yields['yield_pct'] = pd.to_numeric(yields['yield_pct'], errors='coerce')

before = len(yields)
yields = yields.drop_duplicates(subset=['date', 'series'], keep='last')
note('Yields: duplicate rows removed', before - len(yields))

before = len(yields)
yields = yields.dropna(subset=['yield_pct'])
note('Yields: blank (holiday) rows removed', before - len(yields))

yields = yields.sort_values(['series', 'date']).reset_index(drop=True)

# ---------------- SAVE ----------------
prices.to_csv(f'{DIR}/prices_clean.csv', index=False)
yields.to_csv(f'{DIR}/yields_clean.csv', index=False)

report_df = pd.DataFrame(report)
report_df.to_csv('docs/cleaning_report.csv', index=False)

pd.set_option('display.width', 200)
pd.set_option('display.max_colwidth', 80)

print('CLEANING REPORT')
print(report_df.to_string(index=False))

print()
print('FLAGGED MOVES BY ASSET')
print(prices[prices['is_outlier']].groupby('asset').size())

print()
print('5 BIGGEST DAILY MOVES')
top = prices.assign(abs_ret=prices['daily_return'].abs()).nlargest(5, 'abs_ret')
print(top[['date', 'asset', 'daily_return']])

print()
print('FINAL ROW COUNTS')
print('prices:', len(prices), ' yields:', len(yields))