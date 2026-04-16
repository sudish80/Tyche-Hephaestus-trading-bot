# AutoStock AI - Multi-Agent Stock Analysis System

## Overview
A sophisticated stock analysis and trading system featuring:
- **Multi-Agent Analysis** — 6 AI agents analyzing stocks from different angles (technical, fundamental, sentiment, macro, news, risk)
- **5-Phase Pipeline**: Universe Selection → Multi-Agent Analysis → Supervisor → Ranking → Execution
- **C++ Speed Optimization** — High-performance algorithms compiled to native code
- **News Service** — Web scraping, YouTube analysis, LLM filtering, sentiment analysis
- **Broker Support** — Paper, Alpaca, Binance, Interactive Brokers
- **Free Market Data** — yfinance for data without API keys
- **Auto-Discovery** — Find profitable symbols without company list
- **Screener** — Filter stocks by profitability metrics

## Project Structure
```
codefile/
├── backend/           # FastAPI backend
│   ├── agents/       # 6 AI agents
│   ├── pipeline/    # Phase 1-5 pipeline
│   ├── brokers/     # Broker integrations
│   ├── data/        # yfinance data fetcher
│   ├── news/        # News service
│   └── cpp/         # C++ algorithms
├── frontend/         # React dashboard
├── cpp/             # C++ source code
└── docker/
```

## Features
- **Phase 1: Universe Selection** — Auto-discovery or screener-based symbol selection
- **Phase 2: Multi-Agent Analysis** — 6 agents analyze each symbol
- **Phase 3: Supervisor** — Aggregate agent signals
- **Phase 4: Ranking** — Rank symbols by score
- **Phase 5: Execution** — Execute trades via broker
- **News Pipeline** — Scrape web/YouTube → LLM filter → Sentiment analysis
- **Backtesting** — Test strategies on historical data

## Environment Variables
```bash
# Required
OPENAI_API_KEY=sk-...

# Optional (defaults shown)
BROKER=paper                  # paper|alpaca|binance|ib
PAPER_STARTING_CASH=100000
LOG_LEVEL=INFO
DATABASE_URL=sqlite:///db/trading.db

# Broker-specific (when not using paper)
ALPACA_API_KEY=...
ALPACA_SECRET_KEY=...
ALPACA_PAPER=true
BINANCE_API_KEY=...
BINAGE_API_SECRET=...
IB_HOST=127.0.0.1
IB_PORT=7497
```

## Running the Project

### Docker Compose (Recommended)
```bash
docker-compose up -d
```
Services: backend (port 8000), frontend (port 3000), postgres (port 5432)

### Manual
```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn main:app --reload

# Frontend
cd frontend && npm install && npm start
```

### C++ Compilation
```bash
cd cpp
cmake -B build
cmake --build build --config Release
# Outputs to cpp/build/libalgorithms.so (Linux) or algorithms.dll (Windows)
```

## API Endpoints

### Core
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/analyze` | Run full pipeline on symbols |
| GET | `/api/agents` | List all agents and status |
| GET | `/api/pipeline/status` | Pipeline execution status |

### Data
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/screener` | Get profitable symbols |
| GET | `/api/discover` | Auto-discover symbols |
| GET | `/api/quote/<symbol>` | Get quote data |
| GET | `/api/history/<symbol>` | Get historical data |

### Trading
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/order` | Place order |
| GET | `/api/positions` | Get open positions |
| GET | `/api/orders` | Get order history |

### News
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/news/<symbol>` | Get news for symbol |
| GET | `/api/news/sentiment/<symbol>` | Get sentiment analysis |

## Broker Configuration
| Broker | Environment Variables |
|--------|----------------------|
| Paper | `BROKER=paper`, `PAPER_STARTING_CASH` |
| Alpaca | `BROKER=alpaca`, `ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, `ALPACA_PAPER` |
| Binance | `BROKER=binance`, `BINANCE_API_KEY`, `BINANCE_API_SECRET` |
| IB | `BROKER=ib`, `IB_HOST`, `IB_PORT`, `IB_CLIENT_ID` |

## License
MIT License - Commercial use permitted. See LICENSE file.