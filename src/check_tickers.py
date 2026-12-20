import yfinance as yf
from config import ASSETS

for name, ticker in ASSETS.items():
    df = yf.download(ticker, period='max', interval='1d',
                     auto_adjust=False, progress=False)
    if df.empty:
        print(name, ticker, 'NO DATA - check the ticker')
    else:
        print(name, ticker, 'first:', df.index.min().date(),
              'last:', df.index.max().date(), 'rows:', len(df))