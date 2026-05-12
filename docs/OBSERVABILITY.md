# Observability

AETHER-OMNI ships with a full observability stack: Prometheus metrics,
Grafana dashboard, Telegram alerts. All three work together and are
wired into the live process by `scripts.run_multi_market`.

## Components

| Component            | Port | Purpose                                    |
|----------------------|------|--------------------------------------------|
| Prometheus Exporter  | 9090 | Scrape endpoint on the core process        |
| Prometheus           | 9091 | Time-series storage (docker)               |
| Grafana              | 3000 | Dashboards (docker, admin / `aether`)      |
| Telegram Alerts      |  —   | Critical events to an operator chat        |

## Metrics exposed at `/metrics`

```
trading_equity_usd                 gauge
trading_gross_exposure_usd         gauge
trading_drawdown_pct               gauge
trading_latency_ms{quantile}       gauge
trading_regime                     gauge   (numeric code)
trading_ai_score                   gauge
trading_fills_total{market,side}   counter
trading_orders_total{market,result}counter
trading_signals_total{strategy,side}counter
trading_risk_vetoes_total{reason}  counter
trading_dropped_events             gauge
```

## Telegram alerts

Export two env vars (or add to `.env`):

```
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

If either is missing, alerts still flow to the structured logs via the
built-in `LoggerSink`. Rate limits: **5 alerts per 5 minutes per key** —
a storm of rejections won't page you 1000 times.

Alerts include:
- `risk.veto` — warns on most vetoes, **critical** on kill-switch trip
- `order.rejected` — per-market
- `regime.shift` — informational

## Grafana

Open `http://localhost:3000` after `docker compose up`. The AETHER · OMNI
dashboard is auto-provisioned. Default login: `admin` / `aether` (change
via `GF_SECURITY_ADMIN_PASSWORD`).

Dashboard panels:
- Equity, Drawdown, Gross Exposure, Latency p95 (top row stats)
- AETHER · FLOW — live equity curve
- Fills / minute per market
- Signals by strategy
- Risk vetoes by reason
