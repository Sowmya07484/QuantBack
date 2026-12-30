
from datetime import date, timedelta
from pathlib import Path
from typing import Any
import math
import os
import logging

import pandas as pd

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backtest import STRATEGIES, run_backtest, validate_strategy_params
from market_data import MarketDataUnavailable, fetch_stock_data, normalize_ticker
from news_feed import NewsError, fetch_news
import sentiment

logger = logging.getLogger(__name__)


def load_dotenv(path: Path = Path(__file__).with_name(".env")) -> None:
    """Minimal .env reader (KEY=value lines) so GNEWS_API_KEY stays out of the code."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_dotenv()

app = FastAPI(
    title="QuantBack API",
    description="Historical stock strategy backtesting and news sentiment API",
    version="1.1.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://quantback.vercel.app",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BacktestRequest(BaseModel):
    ticker: str = Field(..., min_length=1)
    start_date: date
    end_date: date
    strategy: str
    initial_capital: float = Field(default=100000, gt=0, allow_inf_nan=False)
    params: dict[str, Any] = Field(default_factory=dict)


def warmup_calendar_days(strategy: str, params: dict) -> int:
    """Calendar days of extra history so indicators are valid on the first requested day."""
    if strategy == "ma_crossover":
        bars = params["long_window"]
    elif strategy == "rsi_mean_reversion":
        bars = params["rsi_period"] * 4  # Wilder's EWM needs a few periods to settle
    else:
        bars = 1  # backtesting.py never trades on the very first bar it sees
    # ~250 trading days per 365 calendar days, plus slack for holidays
    return int(bars * 1.5) + 10


def safe_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


@app.get("/")
def root():
    return {"project": "QuantBack API", "status": "running"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/strategies")
def get_strategies():
    return {
        "strategies": [
            {
                "id": "ma_crossover",
                "name": "Moving Average Crossover",
                "parameters": {
                    "short_window": 20,
                    "long_window": 50,
                },
            },
            {
                "id": "rsi_mean_reversion",
                "name": "RSI Mean Reversion",
                "parameters": {
                    "rsi_period": 14,
                    "oversold": 30,
                    "recovery": 50,
                },
            },
            {
                "id": "buy_and_hold",
                "name": "Buy and Hold",
                "parameters": {},
            },
        ]
    }


class MarketDataRequest(BaseModel):
    ticker: str = Field(..., min_length=1)
    start_date: date
    end_date: date



class PriceBar(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class MarketDataResponse(BaseModel):
    ticker: str
    count: int
    data: list[PriceBar]


class EquityPoint(BaseModel):
    date: str
    equity: float | None


class TradeResult(BaseModel):
    entry_time: str
    exit_time: str
    entry_price: float | None
    exit_price: float | None
    size: int
    pnl: float | None
    return_pct: float | None
    closed_at_end: bool


class BacktestResponse(BaseModel):
    ticker: str
    strategy: str
    parameters: dict[str, int | float]
    start_date: str
    end_date: str
    initial_capital: float
    final_equity: float | None
    return_pct: float | None
    buy_hold_return_pct: float | None
    sharpe_ratio: float | None
    max_drawdown_pct: float | None
    win_rate_pct: float | None
    total_trades: int
    equity_curve: list[EquityPoint]
    trades: list[TradeResult]


class NewsArticle(BaseModel):
    title: str
    summary: str | None
    url: str | None
    published_at: str | None
    source: str
    sentiment_label: str | None
    sentiment_score: float | None
    probabilities: dict[str, float] | None


class NewsResponse(BaseModel):
    ticker: str
    query: str
    from_: str = Field(alias="from")
    to: str
    in_backtest_range: bool
    articles: list[NewsArticle]
    sentiment_error: str | None


def request_ticker(request):
    try:
        ticker = normalize_ticker(request.ticker)
        if request.start_date >= request.end_date:
            raise ValueError("start_date must be earlier than end_date.")
        return ticker
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/market-data", response_model=MarketDataResponse)
def market_data(request: MarketDataRequest):
    """Daily OHLCV for the price chart and the buy & hold line on the equity chart."""
    ticker = request_ticker(request)

    try:
        data = fetch_stock_data(
            ticker,
            request.start_date.isoformat(),
            request.end_date.isoformat(),
        )

        records = [
            {
                "date": timestamp.isoformat(),
                "open": safe_float(row["Open"]),
                "high": safe_float(row["High"]),
                "low": safe_float(row["Low"]),
                "close": safe_float(row["Close"]),
                "volume": safe_float(row["Volume"]),
            }
            for timestamp, row in data.iterrows()
        ]

        return {"ticker": ticker, "count": len(records), "data": records}

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MarketDataUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Market data request failed")
        raise HTTPException(status_code=500, detail="Market data request failed.") from exc


@app.post("/api/news", response_model=NewsResponse)
def news_endpoint(request: MarketDataRequest):
    """GNews headlines for the ticker, each scored by Laya.

    The GNews free plan only searches the last 30 days, so for older backtests this returns the
    latest headlines with in_backtest_range=False.
    """
    ticker = request_ticker(request)

    try:
        result = fetch_news(ticker, request.start_date, request.end_date)
    except NewsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("News request failed")
        raise HTTPException(status_code=502, detail="News service unavailable.") from exc

    # headlines are still useful without scores, so a Laya failure isn't fatal
    sentiment_error = sentiment.unavailable_reason()
    scores = [None] * len(result["articles"])
    if sentiment_error is None:
        try:
            scores = sentiment.score_headlines([a["title"] for a in result["articles"]])
            if len(scores) != len(result["articles"]):
                raise ValueError("Sentiment result count mismatch.")
        except Exception as exc:
            logger.warning("Laya sentiment failed", exc_info=True)
            sentiment_error = "Laya sentiment is currently unavailable."
            scores = [None] * len(result["articles"])

    articles = []
    for article, score in zip(result["articles"], scores):
        articles.append({
            **article,
            "sentiment_label": score["label"] if score else None,
            "sentiment_score": score["score"] if score else None,
            "probabilities": score["probabilities"] if score else None,
        })

    return {
        "ticker": ticker,
        **result,
        "articles": articles,
        "sentiment_error": sentiment_error,
    }


@app.post("/api/backtest", response_model=BacktestResponse)
def backtest_endpoint(request: BacktestRequest):
    ticker = request_ticker(request)
    strategy_class = STRATEGIES.get(request.strategy)
    if strategy_class is None:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {request.strategy}")

    try:
        params = validate_strategy_params(strategy_class, request.params)
        # Fetch extra history before start_date so indicators are warmed up on day one;
        # the strategies only trade from start_date (see GatedStrategy in backtest.py).
        try:
            fetch_start = request.start_date - timedelta(
                days=warmup_calendar_days(request.strategy, params)
            )
        except OverflowError as exc:
            raise ValueError("start_date is too early for strategy warm-up.") from exc
        data = fetch_stock_data(
            ticker,
            fetch_start.isoformat(),
            request.end_date.isoformat(),
        )

        start_ts = pd.Timestamp(request.start_date)
        in_range = data[data.index >= start_ts]
        if len(in_range) < 2:
            raise ValueError("Not enough trading days in the selected date range.")

        stats, _ = run_backtest(
            data,
            strategy=strategy_class,
            cash=request.initial_capital,
            params=params,
            trade_from=start_ts,
        )

        # Buy & hold over exactly the requested range. backtesting.py's own figure starts
        # after indicator warm-up, which overstated it (e.g. BSE.NS 2025: +103.9% vs +43.2%).
        closes = in_range["Close"]
        buy_hold_return_pct = (closes.iloc[-1] / closes.iloc[0] - 1) * 100

        # Report the curve for the requested dates only (warm-up bars are flat at cash).
        equity = stats["_equity_curve"]["Equity"]
        equity = equity[equity.index >= start_ts]

        # Sharpe on the requested range; stats["Sharpe Ratio"] would include the flat warm-up.
        daily = equity.pct_change().dropna()
        sharpe_ratio = (
            daily.mean() / daily.std() * math.sqrt(252) if daily.std() > 0 else None
        )

        equity_curve = [
            {
                "date": timestamp.isoformat(),
                "equity": safe_float(value),
            }
            for timestamp, value in equity.items()
        ]

        trades_data = []
        trades = stats.get("_trades")

        if trades is not None and not trades.empty:
            for _, trade in trades.iterrows():
                entry_time = trade.get("EntryTime")
                exit_time = trade.get("ExitTime")

                trades_data.append({
                    "entry_time": (
                        entry_time.isoformat()
                        if hasattr(entry_time, "isoformat")
                        else str(entry_time)
                    ),
                    "exit_time": (
                        exit_time.isoformat()
                        if hasattr(exit_time, "isoformat")
                        else str(exit_time)
                    ),
                    "entry_price": safe_float(trade.get("EntryPrice")),
                    "exit_price": safe_float(trade.get("ExitPrice")),
                    "size": int(trade.get("Size", 0)),
                    "pnl": safe_float(trade.get("PnL")),
                    "return_pct": (
                        safe_float(trade.get("ReturnPct")) * 100
                        if safe_float(trade.get("ReturnPct")) is not None
                        else None
                    ),
                    # still open on the end date, so closed at the last close rather than by a signal
                    "closed_at_end": bool(trade.get("ClosedAtEnd", False)),
                })

        return {
            "ticker": ticker,
            "strategy": request.strategy,
            "parameters": params,
            "start_date": request.start_date.isoformat(),
            "end_date": request.end_date.isoformat(),
            "initial_capital": request.initial_capital,
            "final_equity": safe_float(stats.get("Equity Final [$]")),
            "return_pct": safe_float(stats.get("Return [%]")),
            "buy_hold_return_pct": safe_float(buy_hold_return_pct),
            "sharpe_ratio": safe_float(sharpe_ratio),
            "max_drawdown_pct": safe_float(
                stats.get("Max. Drawdown [%]")
            ),
            "win_rate_pct": safe_float(stats.get("Win Rate [%]")),
            "total_trades": int(stats.get("# Trades", 0)),
            "equity_curve": equity_curve,
            "trades": trades_data,
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MarketDataUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Backtest failed")
        raise HTTPException(status_code=500, detail="Backtest failed.") from exc
