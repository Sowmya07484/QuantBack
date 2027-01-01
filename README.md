![QuantBack Hero](assets/hero.png)

A quantitative trading backtesting platform to evaluate trading strategies using historical stock data, compare performance against Buy & Hold, and explore financial news sentiment.

<p align="center">

[![Overview](https://img.shields.io/badge/Overview-181717?style=for-the-badge)](#1-overview)
[![Features](https://img.shields.io/badge/Features-181717?style=for-the-badge)](#4-key-features)
[![Architecture](https://img.shields.io/badge/Architecture-181717?style=for-the-badge)](#6-system-architecture--workflow)
[![Setup](https://img.shields.io/badge/Setup-181717?style=for-the-badge)](#8-getting-started)

</p>

<p align="center">

[![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-000000?style=flat-square&logo=next.js&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

</p>

---

## 1. Overview

QuantBack is a quantitative trading platform that allows users to test rule-based trading strategies against historical stock market data.

Users can configure strategies, simulate trades, analyze performance metrics, and compare results with a Buy & Hold benchmark through an interactive dashboard.

## 2. Problem Statement

Evaluating trading strategies without historical testing can lead to incomplete conclusions.

QuantBack addresses the need for a platform that enables users to:

- Test trading strategies using historical market data.
- Compare different strategy performances.
- Analyze returns, drawdowns, and risk metrics.
- Examine individual trades and market movements.

## 3. Proposed Solution

QuantBack combines historical market data, strategy simulation, and performance analysis in one application.

It supports three strategies:

- **Moving Average Crossover:** Uses short-term and long-term moving averages to generate trading signals.
- **RSI Mean Reversion:** Uses RSI thresholds to identify potential oversold conditions and exits.
- **Buy & Hold:** Provides a passive investment benchmark for comparison.

The platform also retrieves financial news and analyzes headline sentiment using Laya.

## 4. Key Features

- Historical OHLCV market data retrieval.
- Three configurable trading strategies.
- Interactive strategy configuration.
- Automated trade simulation.
- Performance metrics including total return, maximum drawdown, and Sharpe ratio.
- Equity curve and trading signal visualization.
- Buy & Hold performance comparison.
- Financial news and sentiment analysis.
- Individual trade history and analysis.

## 5. Application Screenshots

### 5.1 Landing Page

![QuantBack Landing Page](screenshots/landing-page.png)

### 5.2 Backtesting Dashboard

![QuantBack Backtesting Dashboard](screenshots/backtesting-dashboard.png)

### 5.3 Performance Analysis

![QuantBack Performance Analysis](screenshots/performance-analysis.png)

### 5.4 Price Chart and Trading Signals

![QuantBack Price Chart and Trading Signals](screenshots/price-signals.png)

## 6. System Architecture & Workflow

```text
             Next.js Frontend
                    |
                    v
              FastAPI Backend
                    |
          +---------+----------+
          |         |          |
          v         v          v
       yfinance  Backtesting  GNews API
                    Engine       |
          |         |            v
          |         |           Laya
          +---------+------------+
                    |
                    v
            Performance Metrics
                    |
                    v
             QuantBack Dashboard
```

**Workflow**

1. Select a stock ticker and date range.
2. Configure a trading strategy and parameters.
3. Retrieve historical market data.
4. Execute the backtest.
5. Calculate performance metrics and generate trade records.
6. Compare results against Buy & Hold.
7. Explore charts and financial news sentiment.

## 7. Technology Stack

| Component | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Data Processing | Pandas, NumPy |
| Market Data | yfinance |
| Backtesting | Backtesting.py |
| News | GNews API |
| Sentiment Analysis | Laya |
| Charts | Recharts |

## 8. Getting Started

### Clone the Repository

```bash
git clone https://github.com/Sowmya07484/QuantBack.git
cd QuantBack
```

### Backend Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the backend project root with your GNews API key:

```env
GNEWS_API_KEY=your_api_key
```

Start the FastAPI server:

```bash
uvicorn app:app --reload
```

### Frontend Setup

Open a new terminal:

```bash
cd frontend
npm ci
```

Create `.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
NEXT_PUBLIC_USE_SAMPLE_DATA=false
```

Start the Next.js development server:

```bash
npm run dev
```

Access the application at `http://localhost:3000`.

API documentation: `http://localhost:8000/docs`

## 9. Project Structure

```text
QuantBack/
├── assets/
│   └── hero.png
├── screenshots/
│   ├── landing-page.png
│   ├── backtesting-dashboard.png
│   ├── performance-analysis.png
│   └── price-signals.png
├── strategies/
├── frontend/
│   ├── app/
│   ├── components/
│   ├── hooks/
│   ├── lib/
│   └── types/
├── app.py
├── backtest.py
├── market_data.py
├── news_feed.py
├── sentiment.py
├── metrics.py
├── requirements.txt
├── tests/
└── README.md
```

## 10. Project Links

<p align="center">

[![GitHub Repository](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Sowmya07484/QuantBack)

[![Python](https://img.shields.io/badge/Python-Documentation-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

[![FastAPI](https://img.shields.io/badge/FastAPI-Documentation-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

[![Next.js](https://img.shields.io/badge/Next.js-Documentation-000000?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/docs)

</p>

---

**Disclaimer:** QuantBack is an educational and research project. Historical backtesting results do not guarantee future investment performance.

## Backend verification

From the project root, with the backend requirements installed, run

```bash
python -m unittest discover -s tests -v
python -m compileall -q app.py backtest.py market_data.py news_feed.py sentiment.py tests
python -c "import app, backtest, market_data, news_feed, sentiment"
```

The tests use synthetic OHLCV bars and mocked providers. They do not require a
GNews key, a Yahoo connection, or a downloaded Laya model.

Daily market data uses an exclusive end date. Successful downloads are cached
in each process for five minutes by ticker and date range. The cache is bounded
to 128 entries and returns copies to callers. Concurrent requests for the same
range share a download. Cache entries are not shared between workers.

Strategy windows are limited to 1,000 bars. RSI requires a period of at least
two and thresholds strictly between 0 and 100. Backtests require enough valid
bars for the selected indicator and at least two bars in the requested range.

Laya loads on the first news request that needs scoring. Set `LAYA_ENABLED=0`
to disable scoring or `LAYA_ENABLED=1` to override the automatic memory check.
Headlines remain available when scoring fails. GNews still requires an API key
and its plan determines the available history.

## API and deployment

FastAPI serves interactive documentation at `/docs` and the OpenAPI schema at
`/openapi.json`. The main routes are

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check API availability |
| GET | `/api/strategies` | List strategies and default parameters |
| POST | `/api/market-data` | Retrieve daily OHLCV bars |
| POST | `/api/backtest` | Run a strategy |
| POST | `/api/news` | Retrieve headlines and optional sentiment scores |

The POST routes accept `ticker`, `start_date` and `end_date` in JSON.
Backtests also accept `strategy`, `initial_capital` and `params`.
The market data end date is exclusive.

For a Render web service, set the build command to
`pip install -r requirements.txt` and the start command to
`uvicorn app:app --host 0.0.0.0 --port $PORT`. Python 3.12 is used for
local backend verification. Set `GNEWS_API_KEY` in the service environment
for news. Laya installs PyTorch and downloads model files when scoring first
runs. Its memory check may disable scoring on smaller instances. Set
`LAYA_ENABLED=0` to disable scoring explicitly.

For Vercel, set the project root to `frontend`. Set
`NEXT_PUBLIC_API_BASE_URL` to the deployed backend origin and
`NEXT_PUBLIC_USE_SAMPLE_DATA=false` before building. Next.js forwards
`/api/*` requests to that origin. Without these settings the dashboard uses
sample data and the proxy points to localhost. Use Node 22.13 or later in the
22.x release line and run `npm ci` followed by `npm run build` to check
the production build.
