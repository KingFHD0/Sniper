# AETHER-OMNI

> The Infinite Scalability Quant Ecosystem

AETHER-OMNI is an industrial-grade, institutional-level, AI-native quant operating
system. It is architected around an event-driven core, autonomous specialized
agents, resilient state recovery, and a Bloomberg-grade minimalist UI.

This repository contains the foundational skeleton — every subsystem is wired
through the central event bus and is independently replaceable. No hardcoded
lot sizes. No static behavior. No retail shortcuts.

## Pillars

- **Event-Driven Core** — asyncio `EventBus` with a pluggable backend (in-process,
  Redis Streams, NATS, Kafka) behind a single interface.
- **Autonomous Agents** — every concern is a supervised `Agent`: Market Data,
  Execution, Risk, Portfolio, AI, Recovery, Monitoring, Strategy Orchestrator.
- **Zero Hardcoding** — dynamic equity-percent sizing, ATR-based stops,
  configuration loaded via Pydantic from `config/aether.yaml` + `.env`.
- **Resilience** — persistent snapshots, checkpoints, self-healing reconnects,
  replay recovery after VPS restart, exchange outage, or feed desync.
- **AI-Native** — feature pipeline, regime classifier, and signal scorer sit on
  stable interfaces so models plug in without touching execution.
- **Institutional UI** — Streamlit + Plotly, jet-black with neon cyan accents,
  glass panels, smooth micro-animations.

## Directory Layout

```
aether/
  core/           event bus, events, Agent, Orchestrator
  data/           market data agent, tick buffer, candle aggregator
  execution/      execution agent, smart router, latency monitor
  strategies/     base strategy, alpha engine, regime classifier
  risk/           Kelly sizer, drawdown guard, kill-switch
  portfolio/      exposure, correlation engine
  ai/             feature pipeline, signal scorer, regime model
  drivers/        broker/exchange adapters
  backtesting/    tick replay, simulator, performance reports
  research/       walk-forward, parameter stress
  monitoring/     telemetry, health, latency
  recovery/       snapshots, checkpoints, replay recovery
  security/       encrypted vault, audit log
  logs/           structured logger
  ui/             Streamlit dashboard
config/           Pydantic settings + aether.yaml
scripts/          run_live, run_ui, run_backtest
deploy/           Dockerfile, compose, nginx, k8s manifests
tests/            pytest suite
docs/             architecture, deployment
```

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Launch the institutional dashboard
make ui

# Launch the live trading orchestrator (paper mode by default)
make run

# Launch ALL markets at once (crypto + forex + gold + stocks)
make multi

# Ingest historical bars from Binance (no credentials required)
make ingest

# Train the attention scorer (hyperbrain) on stored history
make train-attention

# Run backtest
make backtest

# Tests
make test
```

## Multi-Market Trading

AETHER-OMNI trades crypto, forex, gold, indices, and US stocks from one
process. See `docs/MULTI_MARKET.md` for the full guide.

| Venue     | Asset classes                    | Default mode |
|-----------|----------------------------------|--------------|
| Binance   | Crypto spot + futures            | paper        |
| Bybit     | Crypto linear perpetuals         | paper        |
| MT5       | Forex, Gold, Indices             | paper        |
| Alpaca    | US equities, ETFs                | paper        |

Go live per-venue: install the SDK (`pip install -e '.[binance]'`), set
credentials in `.env`, and flip `paper: false` in `config/aether.yaml`.

## Observatory · Memory · Hyperbrain

- `docs/OBSERVABILITY.md` — Prometheus + Grafana + Telegram alerts
- `docs/MEMORY.md`        — TradeLedger with FIFO attribution
- `docs/HYPERBRAIN.md`    — numpy AttentionScorer + PyTorch adapter
- `docs/BRAIN.md`         — feature pipeline + strategy ensemble
- `docs/MULTI_MARKET.md`  — per-venue credentials & setup

## Docker

```bash
docker compose -f deploy/docker-compose.yml up --build
```

See `docs/ARCHITECTURE.md` and `docs/DEPLOYMENT.md` for details.
