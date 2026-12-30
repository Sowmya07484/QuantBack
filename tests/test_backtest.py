import unittest

import numpy as np
import pandas as pd

from backtest import (
    BuyAndHold, MovingAverageCrossover, RSIMeanReversion,
    run_backtest, validate_strategy_params,
)
from tests.helpers import bars


class BacktestTests(unittest.TestCase):
    def test_parameter_validation(self):
        for strategy, params in (
            (MovingAverageCrossover, {"short_window": 5, "long_window": 5}),
            (MovingAverageCrossover, {"long_window": 2.5}),
            (MovingAverageCrossover, {"long_window": 1001}),
            (RSIMeanReversion, {"rsi_period": 1}),
            (RSIMeanReversion, {"oversold": 0}),
            (RSIMeanReversion, {"recovery": float("nan")}),
            (RSIMeanReversion, {"rsi_period": None}),
            (BuyAndHold, {"extra": 1}),
            (BuyAndHold, {"extra": True}),
        ):
            with self.subTest(params=params), self.assertRaises(ValueError):
                validate_strategy_params(strategy, params)
        self.assertEqual(validate_strategy_params(MovingAverageCrossover,
                         {"short_window": "3", "long_window": 8}),
                         {"short_window": 3, "long_window": 8})

    def test_all_strategies_run(self):
        for strategy, params in (
            (MovingAverageCrossover, {"short_window": 3, "long_window": 8}),
            (RSIMeanReversion, {"rsi_period": 5, "oversold": 30, "recovery": 60}),
            (BuyAndHold, {}),
        ):
            with self.subTest(strategy=strategy):
                data = bars()
                start = data.index[20]
                stats, _ = run_backtest(data, strategy, params=params, trade_from=start)
                self.assertEqual(stats["_equity_curve"].index[-1], data.index[-1])
                self.assertTrue(np.isfinite(stats["Equity Final [$]"]))
                trades = stats["_trades"]
                if not trades.empty:
                    self.assertTrue((trades["EntryTime"] >= start).all())
                    self.assertTrue((trades["ExitTime"] <= data.index[-1]).all())

    def test_buy_hold_final_close_and_warmup(self):
        data = bars(20)
        stats, _ = run_backtest(data, BuyAndHold, cash=10000, trade_from=data.index[5])
        trades = stats["_trades"]
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(stats["_equity_curve"]["Equity"].iloc[-1], stats["Equity Final [$]"])
        self.assertAlmostEqual(stats["Equity Final [$]"], 10000 + trades["PnL"].sum())
        self.assertTrue(trades.iloc[0]["ClosedAtEnd"])
        self.assertEqual(trades.iloc[0]["ExitPrice"], data.Close.iloc[-1])
        self.assertEqual(trades.iloc[0]["ExitTime"], data.index[-1])

    def test_invalid_data_and_cash(self):
        with self.assertRaises(ValueError):
            run_backtest(bars(3), MovingAverageCrossover)
        for cash in (0, -1, float("inf"), float("nan")):
            with self.subTest(cash=cash), self.assertRaises(ValueError):
                run_backtest(bars(), BuyAndHold, cash=cash)
        with self.assertRaises(ValueError):
            run_backtest(bars(), BuyAndHold, trade_from=pd.Timestamp("2030-01-01"))
        with self.assertRaises(ValueError):
            run_backtest(bars().drop(columns="Close"), BuyAndHold)
