import numpy as np
import pandas as pd
from sqlalchemy import text

from db import get_engine

CORE = ['Gold', 'Silver', 'SP500', 'Nasdaq100', 'Bitcoin',
        'Treasury_7-10Y_ETF']
TARGET = 'target_vol_5d'

engine = get_engine()


def q(sql):
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)


def rsi(close, n=14):
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(n).mean()
    loss = (-delta.clip(upper=0)).rolling(n).mean()
    return 100 - 100 / (1 + gain / loss)


def make_features(panel, macro):
    """Build features for every asset. Features use only past data."""
    mkt_r = np.log(panel['SP500'] / panel['SP500'].shift(1))
    market = pd.DataFrame({
        'mkt_ret_5d': mkt_r.rolling(5).sum(),
        'mkt_vol_21d': mkt_r.rolling(21).std() * np.sqrt(252),
    })

    frames = []
    for name in CORE:
        p = panel[name]
        r = np.log(p / p.shift(1))
        f = pd.DataFrame({
            'ret_1d': r,
            'ret_5d': r.rolling(5).sum(),
            'ret_21d': r.rolling(21).sum(),
            'ret_63d': r.rolling(63).sum(),
            'abs_ret_1d': r.abs(),
            'vol_5d': r.rolling(5).std() * np.sqrt(252),
            'vol_21d': r.rolling(21).std() * np.sqrt(252),
            'vol_63d': r.rolling(63).std() * np.sqrt(252),
            'dist_sma_50': p / p.rolling(50).mean() - 1,
            'dist_sma_200': p / p.rolling(200).mean() - 1,
            'rsi_14': rsi(p),
            'drawdown': p / p.cummax() - 1,
            # Target: the NEXT 5 days (the only forward-looking column)
            TARGET: np.sqrt((r ** 2).rolling(5).mean().shift(-5) * 252),
        }, index=panel.index)
        f['vol_ratio_5_21'] = f['vol_5d'] / f['vol_21d']
        f = f.join(market).join(macro)
        f['dow'] = f.index.dayofweek
        f['month'] = f.index.month
        f.insert(0, 'asset_name', name)
        frames.append(f)

    out = pd.concat(frames)
    out.index.name = 'feature_date'
    return out.reset_index()


# ---------- 1. Prices: same common-period panel as the EDA ----------
px = q("""
    SELECT f.price_date, d.asset_name, f.adj_close
    FROM analytics.fact_price f
    JOIN analytics.dim_asset d ON d.asset_id = f.asset_id
""")
px['price_date'] = pd.to_datetime(px['price_date'])
wide = px.pivot(index='price_date', columns='asset_name',
                values='adj_close').sort_index()
start = wide[CORE].dropna().index.min()
panel = wide.dropna(subset=['SP500']).loc[start:, CORE].ffill(limit=3)

# ---------- 2. Yields: carry the latest known value forward ----------
yl = q('SELECT yield_date, series, yield_pct FROM analytics.fact_yield')
yl['yield_date'] = pd.to_datetime(yl['yield_date'])
yw = yl.pivot(index='yield_date', columns='series',
              values='yield_pct').sort_index()
y10 = yw['Yield_10Y'].reindex(panel.index, method='ffill')
y2 = yw['Yield_2Y'].reindex(panel.index, method='ffill')
macro = pd.DataFrame({'y10': y10, 'y2': y2,
                      'spread_10y_2y': y10 - y2,
                      'y10_chg_5d': y10.diff(5)})

# ---------- 3. Build features ----------
full = make_features(panel, macro)
FEATURES = [c for c in full.columns
            if c not in ('feature_date', 'asset_name', TARGET)]

# ---------- 4. Leakage test ----------
# Rebuild using data only up to a past date. Features on that date and
# earlier must be IDENTICAL. If not, a feature is peeking at the future.
cut = panel.index[-300]
trunc = make_features(panel.loc[:cut], macro.loc[:cut])
a = full.set_index(['feature_date', 'asset_name'])[FEATURES]
b = trunc.set_index(['feature_date', 'asset_name'])[FEATURES]
a = a.loc[b.index]
max_diff = a.fillna(-999).sub(b.fillna(-999)).abs().max().max()
print('LEAKAGE TEST')
if max_diff < 1e-9:
    print('PASSED: features do not use future data.')
else:
    raise SystemExit('FAILED: a feature uses future data. Do not continue.')

# ---------- 5. Keep rows with complete features ----------
# The last 5 days per asset have no target yet. We KEEP them: they are
# the rows we will forecast from.
ready = full.dropna(subset=FEATURES).reset_index(drop=True)
ready.to_csv('data/processed/features.csv', index=False)

with engine.begin() as conn:
    ready.to_sql('features', conn, schema='analytics',
                 if_exists='replace', index=False, chunksize=10000)

# ---------- 6. Summary ----------
pd.set_option('display.width', 200)
labelled = ready.dropna(subset=[TARGET])

print()
print('FEATURE TABLE')
print('feature columns:', len(FEATURES))
print('total rows:', len(ready), ' rows with a target:', len(labelled))

summary = ready.groupby('asset_name').agg(
    rows=('feature_date', 'count'),
    first_date=('feature_date', 'min'),
    last_date=('feature_date', 'max'),
    avg_target_vol_pct=(TARGET, lambda s: round(s.mean() * 100, 1)),
)
print(summary.to_string())

print()
print('VOLATILITY CLUSTERING: correlation of vol_21d with the next-5-day target')
for name, g in labelled.groupby('asset_name'):
    print(f'{name:20s}', round(g['vol_21d'].corr(g[TARGET]), 2))

print()
print('LAST 7 ROWS FOR SP500 (the final 5 have no target yet)')
cols = ['feature_date', 'vol_5d', 'vol_21d', 'rsi_14', TARGET]
print(ready[ready['asset_name'] == 'SP500'][cols].tail(7).round(3).to_string(index=False))