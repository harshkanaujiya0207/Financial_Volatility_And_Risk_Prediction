import pandas as pd
from sqlalchemy import text

from db import get_engine

pd.set_option('display.width', 250)
pd.set_option('display.max_columns', 30)

engine = get_engine()

# 1. Create or update all views
with open('sql/views.sql') as f:
    views_sql = f.read()

with engine.begin() as conn:
    conn.execute(text(views_sql))
print('Views created.')


def read(query):
    with engine.connect() as conn:
        return pd.read_sql(text(query), conn)


# 2. Preview
print()
print('PERFORMANCE SUMMARY (sorted by CAGR)')
df = read("""
    SELECT asset_name, years, cumulative_return, cagr,
           annual_volatility, worst_day, best_day
    FROM analytics.v_performance_summary
    ORDER BY cagr DESC
""")
print(df.round(3).to_string(index=False))

print()
print('WORST DRAWDOWN PER ASSET')
df = read("SELECT * FROM analytics.v_max_drawdown ORDER BY max_drawdown")
print(df.round(3).to_string(index=False))

print()
print('CORRELATION MATRIX (last 3 years, daily log returns)')
df = read("""
    SELECT asset_1, asset_2, correlation
    FROM analytics.v_correlation
    WHERE period = 'Last 3 years'
""")
flipped = df.rename(columns={'asset_1': 'asset_2', 'asset_2': 'asset_1'})
both = pd.concat([df, flipped[['asset_1', 'asset_2', 'correlation']]])
matrix = both.pivot(index='asset_1', columns='asset_2', values='correlation')
print(matrix.round(2).to_string())

print()
print('CRISIS RETURNS')
df = read("SELECT * FROM analytics.v_crisis_returns")
print(df.pivot(index='asset_name', columns='crisis',
               values='total_return').round(3).to_string())

print()
print('LATEST YIELD CURVE ROWS')
df = read("""
    SELECT * FROM analytics.v_yield_curve
    ORDER BY yield_date DESC LIMIT 5
""")
print(df.round(2).to_string(index=False))

print()
print('ROW COUNTS OF EVERY VIEW')
for v in ['v_performance_summary', 'v_rolling_volatility', 'v_drawdown',
          'v_max_drawdown', 'v_yearly_returns', 'v_correlation',
          'v_yield_curve', 'v_crisis_returns']:
    n = read(f'SELECT COUNT(*) AS n FROM analytics.{v}')['n'][0]
    print(v, n)