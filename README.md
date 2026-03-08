# Financial Investment Assistant

> An AI-powered full-stack financial intelligence platform that aggregates real-time market data, sentiment analysis, whale tracking, and multi-asset analytics into a single unified dashboard.

---

## Features

### Multi-Asset Market Dashboard
- **Crypto** — Live prices, historical charts, correlation matrix
- **Forex** — Real-time currency pairs with trend indicators
- **Stocks** — Equity market data with performance summaries
- **Futures** — Commodities & futures contract tracking
- **Currency Converter** — Live FX conversion widget

### AI Chat & Analysis
- **Ollama Local LLM** — On-device AI chat powered by self-hosted Ollama (no API cost)
- **DeepSeek / ChatGPT** — Cloud AI integration for deep market analysis
- **Landing Chat** — Conversational entry point for new users

### Sentiment Engine
- **News Sentiment** — Real-time NLP scoring across crypto, stocks, forex news feeds
- **Social Sentiment** — Reddit & social media sentiment aggregation
- **Government Sentiment** — Analysis of official government/policy announcements
- **General Sentiment Overview** — Unified sentiment score across all asset classes

### Whale Tracking
- Large on-chain transaction detection via BlockCypher
- Whale movement alerts and analytics dashboard

### Market Shake
- Volatility detection and abnormal market movement alerts
- Historical shake event logs with CSV export

### Correlation Analysis
- Cross-asset correlation matrix (crypto ↔ forex ↔ stocks)
- Customizable time-range correlation explorer

### Research Hub & Calendar
- Economic calendar with event impact ratings
- Research hub for curated investment insights

### User System
- JWT-based authentication (register / login / OTP)
- Subscription tiers with Stripe payment integration
- Referral / Influencer code tracking & commission reports
- User preference profile (risk level, favourite assets)

### Admin Panel
- User management dashboard
- Influencer code performance reports
- System health monitoring

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│ Frontend │
│ React + Vite + Tailwind CSS │
│ (Port 3000) │
└───────────────────┬─────────────────────────────┘
 │ REST API
┌───────────────────▼─────────────────────────────┐
│ Backend │
│ FastAPI (Python) │
│ (Port 8000) │
└──────┬──────────────────────────┬────────────────┘
 │ │
┌──────▼──────┐ ┌────────▼────────┐
│ TimescaleDB │ │ Ollama (LLM) │
│ PostgreSQL │ │ (Port 11434) │
│ (Port 5433) │ └─────────────────┘
└─────────────┘
 │
┌──────▼──────┐
│ Data Layer │
│ (Scheduler) │
│ Ingestion │
└─────────────┘
```

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Vite, Tailwind CSS, Recharts |
| Backend | FastAPI, Python 3.11, Pydantic |
| Database | TimescaleDB (PostgreSQL 17) |
| AI / LLM | Ollama (local), DeepSeek, OpenAI ChatGPT |
| Data Ingestion | Binance API, CoinGecko, Polygon, TwelveData, Reddit, CryptoPanic |
| Payments | Stripe |
| Infrastructure | Docker, Docker Compose |
| Sentiment NLP | Custom ML models + transformers |

---

## Quick Start

### Prerequisites

- [Docker](https://www.docker.com/) & Docker Compose
- Git

### 1. Clone the repository

```bash
git clone https://github.com/SLyliy/Financial-Investment-Assistant.git
cd Financial-Investment-Assistant
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your keys:

```env
# Database
POSTGRES_USER=your_db_user
POSTGRES_PASSWORD=your_db_password
POSTGRES_DB=safeguard

# API Keys
POLYGON_API_KEY=your_polygon_key
TWELVE_DATA_API_KEY=your_twelvedata_key
OPENAI_API_KEY=your_openai_key
DEEPSEEK_API_KEY=your_deepseek_key
REDDIT_CLIENT_ID=your_reddit_client_id
REDDIT_CLIENT_SECRET=your_reddit_secret

# Payments
STRIPE_SECRET_KEY=your_stripe_secret
STRIPE_PUBLISHABLE_KEY=your_stripe_publishable_key

# Email / OTP
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
```

### 3. Start all services

```bash
docker compose up -d
```

This will spin up:
| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Database | localhost:5433 |
| Ollama LLM | http://localhost:11434 |

### 4. Stop services

```bash
docker compose down
```

---

## Project Structure

```
Financial-Investment-Assistant/
├── frontend/ # React + Vite frontend
│ └── src/
│ ├── pages/ # Route-level page components
│ ├── components/ # Reusable UI components
│ ├── services/ # API service layer
│ └── hooks/ # Custom React hooks
├── backend/ # FastAPI backend
│ ├── application/
│ │ ├── clients/ # External API clients (Polygon, TwelveData, etc.)
│ │ └── services/ # Business logic services
│ ├── database/
│ │ ├── schema/ # SQL schema & migrations
│ │ └── scripts/ # DB init & utility scripts
│ └── presentation/ # API route definitions
├── ai/ # AI / ML module
│ └── sentiment/ # Sentiment analysis models & pipeline
├── data/ # Data ingestion schedulers
│ ├── binance_ingestion.py
│ ├── coinGecko_ingestion.py
│ ├── news_ingestion.py
│ ├── reddit_ingest.py
│ └── scheduler.py
├── motion/ # Remotion video generation (optional)
├── docker-compose.yml # Production Docker Compose
├── docker-compose.dev.yml # Development overrides
└── .env.example # Environment variable template
```

---

## Development

### Run in development mode

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

### Backend only (local)

```bash
cd backend
pip install -r requirements.txt
uvicorn application.main:app --reload --port 8000
```

### Frontend only (local)

```bash
cd frontend
npm install
npm run dev
```

---

## API Overview

Full interactive documentation available at: **http://localhost:8000/docs**

| Category | Endpoints |
|----------|-----------|
| Auth | `POST /register`, `POST /login`, `POST /verify-otp` |
| Market Data | `GET /crypto`, `GET /forex`, `GET /stocks`, `GET /futures` |
| Sentiment | `GET /sentiment/news`, `GET /sentiment/social`, `GET /sentiment/government` |
| Whale Tracking | `GET /whale/transactions` |
| AI Chat | `POST /chat`, `POST /chat/deepseek`, `POST /chat/ollama` |
| Correlation | `GET /correlation` |
| Market Shake | `GET /market-shake` |
| Payments | `POST /create-checkout-session`, `POST /webhook` |
| Admin | `GET /admin/users`, `GET /admin/influencer-report` |

---
