# backfill_brent.py
import yfinance as yf

brent = yf.Ticker("BZ=F")
hist = brent.history(start="2015-01-01", end="2026-06-23")
hist = hist.reset_index()
hist.to_parquet("../data/raw/brent_2015_2026.parquet", index=False)
print(f"Guardado: {len(hist)} registros")
print(hist.head())
print(hist.tail())