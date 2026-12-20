import os
import sys
from datetime import datetime

import pandas as pd

DIR = 'data/processed'
os.makedirs('logs', exist_ok=True)

prices = pd.read_csv(f'{DIR}/prices_clean.csv', parse_dates=['date'])
yields = pd.read_csv(f'{DIR}/yields_clean.csv', parse_dates=['date'])
extract_log = pd.read_csv('docs/extraction_log.csv')

today = pd.Timestamp(datetime.today().date())
results = []
bad_rows = []


def check(name, level, bad):
    """bad = table of failing rows. Empty table means the check passed."""
    passed = len(bad) == 0
    results.append({
        'check': name,
        'level': level,
        'result': 'PASS' if passed else 'FAIL',
        'failing_rows': len(bad),
    })
    if not passed:
        b = bad.copy()
        b.insert(0, 'check', name)
        b.insert(1, 'level', level)
        bad_rows.append(b)


# ---------------- PRICES ----------------
required = ['date', 'asset', 'close', 'adj_close']
check('Prices: no blanks in date, asset, close, adj_close', 'ERROR',
      prices[prices[required].isna().any(axis=1)][['date', 'asset']])

check('Prices: one row per date and asset', 'ERROR',
      prices[prices.duplicated(['date', 'asset'], keep=False)][['date', 'asset']])

check('Prices: close and adj_close above 0', 'ERROR',
      prices[(prices['close'] <= 0) | (prices['adj_close'] <= 0)][['date', 'asset']])

check('Prices: no dates in the future', 'ERROR',
      prices[prices['date'] > today][['date', 'asset']])

last_price = prices.groupby('asset')['date'].max()
stale = last_price[(today - last_price).dt.days > 5]
check('Prices: latest date within 5 days of today', 'ERROR',
      stale.reset_index().rename(columns={'date': 'last_date'}))

ohlc = prices.dropna(subset=['high', 'low'])
check('Prices: high is not below low', 'WARNING',
      ohlc[ohlc['high'] < ohlc['low']][['date', 'asset', 'high', 'low']])

check('Prices: close within high and low (0.1 percent tolerance)', 'WARNING',
      ohlc[(ohlc['close'] > ohlc['high'] * 1.001) |
           (ohlc['close'] < ohlc['low'] * 0.999)][['date', 'asset', 'low', 'close', 'high']])

p = prices.sort_values(['asset', 'date']).copy()
p['gap_days'] = p.groupby('asset')['date'].diff().dt.days
check('Prices: no gap longer than 10 days', 'WARNING',
      p[p['gap_days'] > 10][['date', 'asset', 'gap_days']])

check('Prices: daily move above 30 percent (review list)', 'WARNING',
      prices[prices['daily_return'].abs() > 0.30][['date', 'asset', 'daily_return']])

# ---------------- YIELDS ----------------
check('Yields: no blanks', 'ERROR',
      yields[yields[['date', 'series', 'yield_pct']].isna().any(axis=1)][['date', 'series']])

check('Yields: one row per date and series', 'ERROR',
      yields[yields.duplicated(['date', 'series'], keep=False)][['date', 'series']])

check('Yields: values between 0 and 20 percent', 'ERROR',
      yields[(yields['yield_pct'] < 0) | (yields['yield_pct'] > 20)][['date', 'series', 'yield_pct']])

last_yield = yields.groupby('series')['date'].max()
stale_y = last_yield[(today - last_yield).dt.days > 7]
check('Yields: latest date within 7 days of today', 'ERROR',
      stale_y.reset_index().rename(columns={'date': 'last_date'}))

y = yields.sort_values(['series', 'date']).copy()
y['gap_days'] = y.groupby('series')['date'].diff().dt.days
check('Yields: no gap longer than 10 days', 'WARNING',
      y[y['gap_days'] > 10][['date', 'series', 'gap_days']])

# ---------------- ROW COUNT RECONCILIATION ----------------
counts = pd.concat([prices.groupby('asset').size(),
                    yields.groupby('series').size()])
counts = counts.rename('clean_rows').rename_axis('asset').reset_index()
rec = extract_log.merge(counts, on='asset', how='outer')
rec['ratio'] = rec['clean_rows'] / rec['rows']
check('Row counts: cleaned rows at least 99.5 percent of downloaded rows', 'ERROR',
      rec[rec['ratio'].isna() | (rec['ratio'] < 0.995)][['asset', 'rows', 'clean_rows']])

# ---------------- SAVE AND PRINT ----------------
report = pd.DataFrame(results)
report.insert(0, 'run_at', datetime.now().strftime('%Y-%m-%d %H:%M'))
report.to_csv('docs/validation_report.csv', index=False)

errors = pd.concat(bad_rows) if bad_rows else pd.DataFrame()
errors.to_csv('logs/validation_errors.csv', index=False)

pd.set_option('display.width', 200)
pd.set_option('display.max_colwidth', 70)

print('VALIDATION REPORT')
print(report[['check', 'level', 'result', 'failing_rows']].to_string(index=False))

if len(errors) > 0:
    print()
    print('FIRST ROWS OF EACH FAILED CHECK')
    for name, grp in errors.groupby('check'):
        print()
        print(name)
        print(grp.drop(columns=['check', 'level']).dropna(axis=1, how='all')
              .head(5).to_string(index=False))

blocking = report[(report['level'] == 'ERROR') & (report['result'] == 'FAIL')]
print()
if len(blocking) > 0:
    print('VALIDATION FAILED: fix the ERROR checks, rerun clean.py, validate again.')
    sys.exit(1)
else:
    print('VALIDATION PASSED: safe to load into PostgreSQL.')