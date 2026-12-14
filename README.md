 

\<p align="center">

### TEST THE STRATEGY. MEASURE THE RISK. UNDERSTAND THE EVIDENCE.

A quantitative trading backtesting platform to evaluate trading strategies using historical stock data, compare performance against Buy & Hold, and explore financial news sentiment.

\</p>

\<p align="center">



\


\</p>

---

## 1. Overview

QuantBack is a quantitative trading platform that allows users to test rule-based trading strategies against historical stock market data.

Users can configure strategies, simulate trades, analyze performance metrics and compare results with a Buy & Hold benchmark through an interactive dashboard.

## 2. Problem Statement

Evaluating trading strategies without historical testing can lead to incomplete conclusions.

QuantBack addresses the need for a platform that enables users to:

- Test trading strategies using historical market data.
- Compare different strategy performances.
- Analyze returns, drawdowns and risk metrics.
- Examine individual trades and market movements.

## 3. Proposed Solution

QuantBack combines historical market data, strategy simulation and performance analysis in one application.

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
- Performance metrics including total return, maximum drawdown and Sharpe ratio.
- Equity curve and trading signal visualization.
- Buy & Hold performance comparison.
- Financial news and sentiment analysis.
- Individual trade history and analysis.

## 5. Application Screenshots

**5.1 Landing Page**



**5.2 Backtesting Dashboard**



**5.3 Performance Analysis**



**5.4 Price Chart and Trading Signals**



## 6. System Architecture & Workflow

```text
       Next.js Frontend
               |
               v
        FastAPI Backend
               |
       +-------+--------+
       |       |        |
       v       v        v
   yfinance Backtesting GNews
             Engine      |
       |       |         v
       |       |       Laya
       +-------+---------+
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

| Component          | Technologies               |
| ------------------ | -------------------------- |
| Frontend           | Next.js, React, TypeScript |
| Styling            | Tailwind CSS               |
| Backend            | Python, FastAPI            |
| Data Processing    | Pandas, NumPy              |
| Market Data        | yfinance                   |
| Backtesting        | Backtesting.py             |
| News               | GNews API                  |
| Sentiment Analysis | Laya                       |
| Charts             | Recharts                   |

## 8. Getting Started

**Clone the repository**

```bash
git clone https://github.com/Sowmya07484/QuantBack.git
cd QuantBack
```

**Backend setup**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file with your GNews API key:

```env
GNEWS_API_KEY=your_api_key
```

Start FastAPI:

```bash
uvicorn app:app --reload
```

**Frontend setup**

```bash
cd frontend
npm install
```

Create `.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
NEXT_PUBLIC_USE_SAMPLE_DATA=false
```

Start Next.js:

```bash
npm run dev
```

Access the application at `http://localhost:3000`.

API documentation: `http://localhost:8000/docs`

## 9. Project Structure

```text
QuantBack/
├── app.py
├── backtest.py
├── market_data.py
├── news_feed.py
├── sentiment.py
├── metrics.py
├── strategies/
├── frontend/
│   ├── app/
│   ├── components/
│   ├── hooks/
│   ├── lib/
│   └── types/
├── requirements.txt
├── screenshots/
└── README.md
```

## 10. Project Links

\<p align="center">   \<a href="[https://github.com/Sowmya07484/QuantBack](https://github.com/Sowmya07484/QuantBack)">     \<img src="[https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github&logoColor=white](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge\&logo=github\&logoColor=white)" />   \</a>   \<a href="[https://www.python.org/](https://www.python.org/)">     \<img src="[https://img.shields.io/badge/Python-Documentation-3776AB?style=for-the-badge&logo=python&logoColor=white](https://img.shields.io/badge/Python-Documentation-3776AB?style=for-the-badge\&logo=python\&logoColor=white)" />   \</a>   \<a href="[https://fastapi.tiangolo.com/](https://fastapi.tiangolo.com/)">     \<img src="[https://img.shields.io/badge/FastAPI-Documentation-009688?style=for-the-badge&logo=fastapi&logoColor=white](https://img.shields.io/badge/FastAPI-Documentation-009688?style=for-the-badge\&logo=fastapi\&logoColor=white)" />   \</a>   \<a href="[https://nextjs.org/docs](https://nextjs.org/docs)">     \<img src="[https://img.shields.io/badge/Next.js-Documentation-000000?style=for-the-badge&logo=next.js&logoColor=white](https://img.shields.io/badge/Next.js-Documentation-000000?style=for-the-badge\&logo=next.js\&logoColor=white)" />   \</a> \</p>

---
**Disclaimer:** QuantBack is an educational and research project. Historical backtesting results do not guarantee future investment performance.
