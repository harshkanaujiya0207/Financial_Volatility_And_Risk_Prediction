import os
from datetime import datetime

import pandas as pd
import yfinance as yf

from config import ASSETS

RAW_DIR = 'data/raw'
os.makedirs(RAW_DIR, exist_ok=True)

log_rows = []

for name, ticker in ASSETS.items():
    print('Downloading', name, ticker)
    df = yf.download(ticker, period='max', interval='1d',
                     auto_adjust=False, progress=False)

    # Newer yfinance returns two header rows; keep only the first one
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    file_path = f'{RAW_DIR}/{name}_raw.csv'
    df.to_csv(file_path)

    log_rows.append({
        'asset': name,
        'ticker': ticker,
        'source': 'Yahoo Finance',
        'downloaded_at': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'first_date': df.index.min().date(),
        'last_date': df.index.max().date(),
        'rows': len(df),
        'file': file_path,
    })

log = pd.DataFrame(log_rows)
log.to_csv('docs/extraction_log.csv', index=False)
print(log)