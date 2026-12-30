import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app
from market_data import MarketDataUnavailable
from news_feed import NewsError
from tests.helpers import bars


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = {"ticker": " aapl ", "start_date": "2024-02-01", "end_date": "2024-05-01"}
        self.backtest = {**self.payload, "strategy": "buy_and_hold", "initial_capital": 10000}

    def tearDown(self):
        self.client.close()

    def test_health_and_strategies(self):
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})
        self.assertEqual(len(self.client.get("/api/strategies").json()["strategies"]), 3)

    @patch("app.fetch_stock_data")
    def test_market_response_and_errors(self, fetch):
        fetch.return_value = bars(5)
        response = self.client.post("/api/market-data", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ticker"], "AAPL")
        self.assertEqual(response.json()["count"], 5)
        for payload in ({**self.payload, "ticker": "  "},
                        {**self.payload, "ticker": "A B"},
                        {**self.payload, "end_date": "2024-01-01"}):
            self.assertEqual(self.client.post("/api/market-data", json=payload).status_code, 400)
        fetch.side_effect = MarketDataUnavailable("Provider unavailable.")
        self.assertEqual(self.client.post("/api/market-data", json=self.payload).status_code, 502)

    @patch("app.fetch_stock_data")
    def test_backtest_success_and_validation_before_fetch(self, fetch):
        fetch.return_value = bars(100)
        response = self.client.post("/api/backtest", json=self.backtest)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["ticker"], "AAPL")
        self.assertEqual(body["total_trades"], len(body["trades"]))
        self.assertTrue(body["trades"][0]["closed_at_end"])
        self.assertTrue(all(p["date"] >= "2024-02-01" for p in body["equity_curve"]))
        fetch.reset_mock()
        for changes in (
            {"strategy": "missing"},
            {"params": {"extra": 1}},
            {"strategy": "ma_crossover", "params": {"short_window": 20, "long_window": 5}},
            {"strategy": "rsi_mean_reversion", "params": {"rsi_period": None}},
            {"ticker": ""},
            {"initial_capital": -1},
            {"start_date": "invalid"},
        ):
            with self.subTest(changes=changes):
                self.assertIn(self.client.post("/api/backtest", json={**self.backtest, **changes}).status_code,
                              (400, 422))
        fetch.assert_not_called()

    @patch("app.fetch_stock_data")
    def test_insufficient_and_unexpected_failures(self, fetch):
        fetch.return_value = bars(5)
        self.assertEqual(self.client.post("/api/backtest", json=self.backtest).status_code, 400)
        fetch.side_effect = RuntimeError("private error")
        response = self.client.post("/api/backtest", json=self.backtest)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private error", response.text)

    @patch("app.fetch_news")
    @patch("app.sentiment.unavailable_reason", return_value=None)
    @patch("app.sentiment.score_headlines", side_effect=RuntimeError("model failed"))
    def test_news_survives_sentiment_failure(self, score, reason, fetch):
        fetch.return_value = {
            "query": '"Apple"', "from": "2024-02-01", "to": "2024-04-30",
            "in_backtest_range": True,
            "articles": [{"title": "Results", "summary": None, "url": None,
                          "published_at": None, "source": "Test"}],
        }
        response = self.client.post("/api/news", json=self.payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNotNone(response.json()["sentiment_error"])
        self.assertIsNone(response.json()["articles"][0]["sentiment_score"])

    @patch("app.fetch_news", side_effect=NewsError("Not configured", 503))
    def test_news_provider_error(self, fetch):
        response = self.client.post("/api/news", json=self.payload)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"], "Not configured")
