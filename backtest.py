
import math

import pandas as pd
from backtesting import Backtest, Strategy
from backtesting.lib import crossover

from market_data import COLUMNS, validate_ohlcv


class GatedStrategy(Strategy):
    """Computes indicators on warm-up bars but only trades from `trade_from` onwards.

    The API fetches extra history before the requested start date so indicators such as a
    50-day SMA are already valid on day one; this gate stops trades inside that warm-up window.
    """

    trade_from = None  # pd.Timestamp; None trades from the first bar
    trade_until = None  # pd.Timestamp; no new signals on or after this bar

    def can_trade(self):
        now = self.data.index[-1]
        if self.trade_from is not None and now < self.trade_from:
            return False
        return self.trade_until is None or now < self.trade_until


class MovingAverageCrossover(GatedStrategy):
    short_window = 20
    long_window = 50

    def init(self):
        close = self.data.Close
        self.short_ma = self.I(
            lambda x: pd.Series(x).rolling(self.short_window).mean(),
            close,
        )
        self.long_ma = self.I(
            lambda x: pd.Series(x).rolling(self.long_window).mean(),
            close,
        )

    def next(self):
        if not self.can_trade():
            return
        # enter only on an actual cross, not because the short SMA already sits above the long one
        if crossover(self.short_ma, self.long_ma):
            if not self.position:
                self.buy()
        elif crossover(self.long_ma, self.short_ma):
            if self.position:
                self.position.close()


class RSIMeanReversion(GatedStrategy):
    rsi_period = 14
    oversold = 30
    recovery = 50

    def init(self):
        close = pd.Series(self.data.Close)

        def calculate_rsi(prices):
            delta = pd.Series(prices).diff()
            gains = delta.clip(lower=0)
            losses = -delta.clip(upper=0)

            avg_gain = gains.ewm(
                alpha=1 / self.rsi_period,
                min_periods=self.rsi_period,
                adjust=False,
            ).mean()
            avg_loss = losses.ewm(
                alpha=1 / self.rsi_period,
                min_periods=self.rsi_period,
                adjust=False,
            ).mean()

            rs = avg_gain / avg_loss.replace(0, float("nan"))
            rsi = 100 - (100 / (1 + rs))
            rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100)
            rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50)
            return rsi.fillna(50).to_numpy()

        self.rsi = self.I(calculate_rsi, close)

    def next(self):
        if not self.can_trade():
            return
        if not self.position and self.rsi[-1] < self.oversold:
            self.buy()
        elif self.position and self.rsi[-1] >= self.recovery:
            self.position.close()


class BuyAndHold(GatedStrategy):
    def init(self):
        self.has_bought = False

    def next(self):
        if not self.can_trade():
            return
        if not self.has_bought:
            self.buy()
            self.has_bought = True


STRATEGIES = {
    "ma_crossover": MovingAverageCrossover,
    "rsi_mean_reversion": RSIMeanReversion,
    "buy_and_hold": BuyAndHold,
}


def _number(value, name, integer=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a number.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a number.") from exc
    if not math.isfinite(number) or (integer and not number.is_integer()):
        raise ValueError(f"{name} must be a finite {'integer' if integer else 'number'}.")
    return int(number) if integer else number


def validate_strategy_params(strategy, params=None):
    """Normalize parameters once for both API requests and direct backtests."""
    allowed = {
        MovingAverageCrossover: {"short_window", "long_window"},
        RSIMeanReversion: {"rsi_period", "oversold", "recovery"},
        BuyAndHold: set(),
    }
    if strategy not in allowed:
        raise ValueError("Unsupported strategy class.")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise ValueError("Strategy parameters must be an object.")
    unexpected = set(params) - allowed[strategy]
    if unexpected:
        raise ValueError(f"Unexpected parameters: {', '.join(sorted(unexpected))}")

    if strategy is MovingAverageCrossover:
        short = _number(params.get("short_window", 20), "short_window", True)
        long = _number(params.get("long_window", 50), "long_window", True)
        if not 1 <= short < long <= 1000:
            raise ValueError("Moving average windows must satisfy 1 <= short_window < long_window <= 1000.")
        return {"short_window": short, "long_window": long}
    if strategy is RSIMeanReversion:
        period = _number(params.get("rsi_period", 14), "rsi_period", True)
        oversold = _number(params.get("oversold", 30), "oversold")
        recovery = _number(params.get("recovery", 50), "recovery")
        if not 2 <= period <= 1000:
            raise ValueError("rsi_period must be between 2 and 1000.")
        if not 0 < oversold < recovery < 100:
            raise ValueError("RSI levels must satisfy 0 < oversold < recovery < 100.")
        return {"rsi_period": period, "oversold": oversold, "recovery": recovery}
    return {}


def run_backtest(data, strategy=MovingAverageCrossover, cash=100000, params=None, trade_from=None):
    """Run a strategy on validated daily bars, excluding warm-up trades."""
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame")
    if not set(COLUMNS).issubset(data.columns):
        raise ValueError(f"Data must contain columns: {COLUMNS}")
    strategy_kwargs = validate_strategy_params(strategy, params)
    cash = _number(cash, "Initial capital")
    if cash <= 0:
        raise ValueError("Initial capital must be greater than zero")
    data = validate_ohlcv(data, "backtest")
    if strategy is MovingAverageCrossover:
        minimum = strategy_kwargs["long_window"] + 2
    elif strategy is RSIMeanReversion:
        minimum = strategy_kwargs["rsi_period"] + 2
    else:
        minimum = 2
    if len(data) < minimum:
        raise ValueError(f"Not enough historical data for this strategy (need at least {minimum} bars).")
    if trade_from is not None:
        trade_from = pd.Timestamp(trade_from)
        if pd.isna(trade_from) or trade_from.tzinfo is not None:
            raise ValueError("trade_from must be a valid timezone-free date.")
        if (data.index >= trade_from).sum() < 2:
            raise ValueError("Not enough trading days in the selected date range.")
        strategy_kwargs["trade_from"] = trade_from

    # backtesting.py force-closes open trades at the last bar's *open*, which drops the final
    # day's move. Pad one synthetic bar priced at the last close so that close-out fills at the
    # last close instead; no new signals are taken on the last real bar or the pad.
    last_time = data.index[-1]
    pad_time = last_time + pd.Timedelta(days=1)
    last_close = data["Close"].iloc[-1]
    pad = pd.DataFrame(
        {"Open": last_close, "High": last_close, "Low": last_close, "Close": last_close, "Volume": 0},
        index=pd.DatetimeIndex([pad_time], name=data.index.name),
    )
    padded = pd.concat([data[COLUMNS], pad])
    strategy_kwargs["trade_until"] = last_time

    engine = Backtest(
        padded,
        strategy,
        cash=cash,
        commission=0.001,
        exclusive_orders=True,
        # close positions still open on the last bar so they count in trades and win rate
        finalize_trades=True,
    )

    stats = engine.run(**strategy_kwargs)

    # Drop the pad bar again and flag the trades it closed as end-of-period close-outs.
    curve = stats["_equity_curve"].copy()
    # The pad settles the final exit commission. Attribute it to the last real bar.
    curve.loc[last_time, "Equity"] = curve.loc[pad_time, "Equity"]
    curve = curve.loc[:last_time].copy()
    curve["DrawdownPct"] = 1 - curve["Equity"] / curve["Equity"].cummax()
    stats["_equity_curve"] = curve
    stats["Max. Drawdown [%]"] = -float(curve["DrawdownPct"].max()) * 100
    trades = stats["_trades"]
    if trades is not None and not trades.empty:
        trades = trades.copy()
        trades["ClosedAtEnd"] = trades["ExitTime"] == pad_time
        trades.loc[trades["ClosedAtEnd"], "ExitTime"] = last_time
        stats["_trades"] = trades
    return stats, engine
