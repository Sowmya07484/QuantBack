"""Validated daily OHLCV downloads with a bounded, short-lived cache."""

from concurrent.futures import Future
from datetime import date
import re
from threading import Lock
from time import monotonic

import numpy as np
import pandas as pd
import yfinance as yf


COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
_TICKER = re.compile(r"[A-Z0-9^][A-Z0-9.^=\-]{0,31}")
_CACHE_TTL = 300
_CACHE_SIZE = 128
_cache = {}
_pending = {}
_lock = Lock()


class MarketDataUnavailable(Exception):
    """The upstream market data provider failed or returned unusable data."""


def normalize_ticker(ticker: str) -> str:
    symbol = ticker.strip().upper()
    if not _TICKER.fullmatch(symbol):
        raise ValueError("Please enter a valid stock ticker.")
    return symbol


def validate_range(start_date, end_date) -> tuple[date, date]:
    try:
        start = date.fromisoformat(str(start_date))
        end = date.fromisoformat(str(end_date))
    except (TypeError, ValueError) as exc:
        raise ValueError("Dates must use YYYY-MM-DD format.") from exc
    if start >= end:
        raise ValueError("start_date must be earlier than end_date.")
    return start, end


def validate_ohlcv(data: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if not isinstance(data, pd.DataFrame) or data.empty:
        raise ValueError(f"No historical data found for {ticker}. Check the ticker and date range.")

    data = data.copy()
    if isinstance(data.columns, pd.MultiIndex):
        # yfinance can return (field, ticker) or (ticker, field).
        levels = [i for i in range(data.columns.nlevels)
                  if set(COLUMNS).issubset(set(data.columns.get_level_values(i)))]
        if len(levels) != 1:
            raise MarketDataUnavailable("Market data is missing required OHLCV columns.")
        field_level = levels[0]
        other_levels = [i for i in range(data.columns.nlevels) if i != field_level]
        if any(len(data.columns.get_level_values(i).unique()) != 1 for i in other_levels):
            raise MarketDataUnavailable("Market data contains multiple tickers.")
        if len(other_levels) == 1:
            symbol = str(data.columns.get_level_values(other_levels[0])[0]).upper()
            if symbol != ticker.upper():
                raise MarketDataUnavailable("Market data returned a different ticker.")
        data.columns = data.columns.get_level_values(field_level)

    if not set(COLUMNS).issubset(data.columns) or data.columns.duplicated().any():
        raise MarketDataUnavailable("Market data is missing required OHLCV columns.")
    if not isinstance(data.index, pd.DatetimeIndex):
        raise MarketDataUnavailable("Market data has an invalid date index.")
    if data.index.tz is not None:
        data.index = data.index.tz_localize(None)
    data = data.loc[~data.index.isna(), COLUMNS].apply(pd.to_numeric, errors="coerce")
    data = data.replace([np.inf, -np.inf], np.nan).dropna()
    valid = (
        (data[["Open", "High", "Low", "Close"]] > 0).all(axis=1)
        & (data["Volume"] >= 0)
        & (data["High"] >= data[["Open", "Low", "Close"]].max(axis=1))
        & (data["Low"] <= data[["Open", "High", "Close"]].min(axis=1))
    )
    data = data.loc[valid].sort_index()
    data = data.loc[~data.index.duplicated(keep="last")]
    if len(data) < 2:
        raise ValueError("Not enough valid historical prices to backtest.")
    return data


def fetch_stock_data(ticker, start_date, end_date):
    """Fetch daily bars. The end date is exclusive, as in yfinance."""
    ticker = normalize_ticker(ticker)
    start, end = validate_range(start_date, end_date)
    key = (ticker, start, end)
    with _lock:
        cached = _cache.get(key)
        if cached is not None and cached[0] > monotonic():
            return cached[1].copy()
        future = _pending.get(key)
        owner = future is None
        if owner:
            future = _pending[key] = Future()

    if not owner:
        return future.result().copy()

    try:
        try:
            raw = yf.download(ticker, start=start.isoformat(), end=end.isoformat(),
                              auto_adjust=True, progress=False, threads=False, timeout=10)
        except Exception as exc:
            raise MarketDataUnavailable("Market data provider could not be reached.") from exc
        data = validate_ohlcv(raw, ticker)
        data = data.loc[(data.index >= pd.Timestamp(start)) & (data.index < pd.Timestamp(end))]
        if len(data) < 2:
            raise ValueError("Not enough valid historical prices in the selected date range.")
        with _lock:
            if len(_cache) >= _CACHE_SIZE:
                _cache.pop(next(iter(_cache)))
            _cache[key] = (monotonic() + _CACHE_TTL, data.copy())
            future.set_result(data)
        return data.copy()
    except Exception as exc:
        with _lock:
            future.set_exception(exc)
        raise
    finally:
        with _lock:
            _pending.pop(key, None)
