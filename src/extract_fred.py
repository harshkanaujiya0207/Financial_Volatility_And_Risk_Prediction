import os
from datetime import datetime

import pandas as pd

RAW_DIR = 'data/raw'
os.makedirs(RAW_DIR, exist_ok=True)

SERIES = {
    'Yield_3M': 'DGS3MO',
    'Yield_2Y': 'DGS2',
    'Yield_5Y': 'DGS5',
    'Yield_10Y': 'DGS10',
    'Yield_30Y': 'DGS30',
}

log_rows = []

for name, series_id in SERIES.items():
    print('Downloading', name, series_id)
    url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}'
    df = pd.read_csv(url, na_values='.')

    file_path = f'{RAW_DIR}/{name}_raw.csv'
    df.to_csv(file_path, index=False)

    valid = df.dropna()
    dates = pd.to_datetime(valid.iloc[:, 0])

    log_rows.append({
        'asset': name,
        'ticker': series_id,
        'source': 'FRED',
        'downloaded_at': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'first_date': dates.min().date(),
        'last_date': dates.max().date(),
        'rows': len(valid),
        'file': file_path,
    })

new_log = pd.DataFrame(log_rows)

log_path = 'docs/extraction_log.csv'
old_log = pd.read_csv(log_path)
full_log = pd.concat([old_log, new_log]).drop_duplicates(
    subset='asset', keep='last')
full_log.to_csv(log_path, index=False)
print(full_log)