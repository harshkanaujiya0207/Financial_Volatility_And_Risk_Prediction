import yfinance as yf

data = yf.download('^GSPC', period='5d', interval='1d')
print(data)