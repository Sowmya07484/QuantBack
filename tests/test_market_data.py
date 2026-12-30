import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import market_data as md
from tests.helpers import bars


class MarketDataTests(unittest.TestCase):
    def setUp(self):
        md._cache.clear()

    def test_normalization_and_dates(self):
        self.assertEqual(md.normalize_ticker(" brk-b "), "BRK-B")
        for ticker in ("", "AAPL MSFT", "../AAPL", "A" * 33):
            with self.subTest(ticker=ticker), self.assertRaises(ValueError):
                md.normalize_ticker(ticker)
        for start, end in (("bad", "2024-01-01"), ("2024-02-01", "2024-01-01")):
            with self.assertRaises(ValueError):
                md.validate_range(start, end)

    def test_multiindex_cleanup_and_copy(self):
        data = bars(5)
        data.iloc[1, 0] = np.nan
        data.iloc[2, 3] = np.inf
        data = pd.concat({"AAPL": data}, axis=1).iloc[::-1]
        result = md.validate_ohlcv(data, "AAPL")
        self.assertEqual(len(result), 3)
        self.assertTrue(result.index.is_monotonic_increasing)
        self.assertEqual(list(result.columns), md.COLUMNS)

    def test_invalid_schema_and_prices(self):
        with self.assertRaises(md.MarketDataUnavailable):
            md.validate_ohlcv(bars().drop(columns="Volume"), "AAPL")
        with self.assertRaises(md.MarketDataUnavailable):
            md.validate_ohlcv(pd.concat({"MSFT": bars(3)}, axis=1), "AAPL")
        data = bars(3)
        data["Low"] = 0
        with self.assertRaises(ValueError):
            md.validate_ohlcv(data, "AAPL")
        with self.assertRaises(ValueError):
            md.validate_ohlcv(pd.DataFrame(), "AAPL")

    @patch("market_data.yf.download")
    def test_cached_download_isolated_and_exclusive_end(self, download):
        download.return_value = bars(5)
        first = md.fetch_stock_data(" aapl ", "2024-01-01", "2024-01-05")
        first.iloc[0, 0] = 999
        second = md.fetch_stock_data("AAPL", "2024-01-01", "2024-01-05")
        self.assertNotEqual(second.iloc[0, 0], 999)
        self.assertEqual(len(second), 4)
        download.assert_called_once()
        self.assertEqual(download.call_args.kwargs["timeout"], 10)

    @patch("market_data.yf.download")
    def test_failure_not_cached(self, download):
        download.side_effect = [TimeoutError(), bars(5)]
        with self.assertRaises(md.MarketDataUnavailable):
            md.fetch_stock_data("AAPL", "2024-01-01", "2024-02-01")
        self.assertEqual(len(md.fetch_stock_data("AAPL", "2024-01-01", "2024-02-01")), 5)
        self.assertEqual(download.call_count, 2)

    @patch("market_data.yf.download")
    def test_expired_cache_refreshes(self, download):
        download.return_value = bars(5)
        with patch("market_data.monotonic", side_effect=[0, 301, 301]):
            md.fetch_stock_data("AAPL", "2024-01-01", "2024-02-01")
            md.fetch_stock_data("AAPL", "2024-01-01", "2024-02-01")
        self.assertEqual(download.call_count, 2)

    @patch("market_data.yf.download")
    def test_concurrent_requests_share_download(self, download):
        from concurrent.futures import Future, ThreadPoolExecutor
        from threading import Event

        started, waiting = Event(), Event()

        class ObservedFuture(Future):
            def result(self, timeout=None):
                waiting.set()
                return super().result(timeout)

        def fetch(*args, **kwargs):
            started.set()
            if not waiting.wait(5):
                raise RuntimeError("Second request did not arrive")
            return bars(5)

        download.side_effect = fetch
        with patch("market_data.Future", ObservedFuture), ThreadPoolExecutor(2) as pool:
            first = pool.submit(md.fetch_stock_data, "AAPL", "2024-01-01", "2024-02-01")
            self.assertTrue(started.wait(5))
            second = pool.submit(md.fetch_stock_data, "AAPL", "2024-01-01", "2024-02-01")
            self.assertTrue(first.result().equals(second.result()))
        download.assert_called_once()
