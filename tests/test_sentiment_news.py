import os
import unittest
from datetime import date
from unittest.mock import patch, Mock

import httpx

import news_feed
import sentiment


class SentimentNewsTests(unittest.TestCase):
    @patch.dict(os.environ, {"LAYA_ENABLED": "0"})
    def test_disabled_model_is_not_loaded(self):
        with patch("sentiment.get_router") as router:
            self.assertIsNotNone(sentiment.unavailable_reason())
            self.assertEqual(sentiment.score_headlines([]), [])
            with self.assertRaises(RuntimeError):
                sentiment.score_headlines(["Headline"])
            router.assert_not_called()

    @patch.dict(os.environ, {"LAYA_ENABLED": ""})
    @patch("sentiment._memory_limit_bytes", return_value=512 * 1024**2)
    def test_small_host_disables_model(self, memory):
        self.assertIn("turned off", sentiment.unavailable_reason())

    def test_news_window(self):
        today = date(2024, 5, 31)
        self.assertEqual(news_feed.news_window(date(2024, 1, 1), date(2024, 2, 1), today),
                         (date(2024, 5, 2), today, False))
        self.assertEqual(news_feed.news_window(date(2024, 5, 10), date(2024, 5, 20), today),
                         (date(2024, 5, 10), date(2024, 5, 20), True))

    @patch.dict(os.environ, {"GNEWS_API_KEY": "test-key"})
    @patch("news_feed.httpx.get")
    def test_news_bad_response_and_timeout(self, get):
        news_feed._search.cache_clear()
        get.return_value = Mock(status_code=200)
        get.return_value.json.side_effect = ValueError("bad JSON")
        with self.assertRaises(news_feed.NewsError):
            news_feed._search("test", date(2024, 1, 1), date(2024, 1, 2), 10)
        get.side_effect = httpx.ReadTimeout("sensitive URL")
        with self.assertRaises(news_feed.NewsError) as error:
            news_feed._search("test", date(2024, 1, 1), date(2024, 1, 2), 10)
        self.assertNotIn("sensitive", str(error.exception))

    @patch("sentiment.unavailable_reason", return_value=None)
    @patch("sentiment.get_router")
    def test_scores_are_mapped_without_loading_laya(self, router, reason):
        import sys
        from types import SimpleNamespace

        result = SimpleNamespace(
            probabilities={"sentiment": {"positive": 0.8, "neutral": 0.1, "negative": 0.1}},
            values={"sentiment": {"choice": "positive"}},
        )
        module = SimpleNamespace(decide_batch=Mock(return_value=[result]))
        with patch.dict(sys.modules, {"laya": module}):
            scores = sentiment.score_headlines(["Results improve"])
        self.assertEqual(scores[0]["label"], "positive")
        self.assertEqual(scores[0]["score"], 0.7)
        router.assert_called_once()
