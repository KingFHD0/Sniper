# AETHER-OMNI Architecture

## 1. Topology

AETHER-OMNI is a mesh of autonomous agents communicating exclusively through
the `EventBus`. No agent imports another agent's internals. The only shared
contract is the set of typed events in `aether/core/events.py`.

```
 ┌──────────────┐   TickEvent      ┌──────────────┐   SignalEvent   ┌──────────────┐
 │ MarketData   ├─────────────────▶│ AlphaEngine  ├────────────────▶│  AIAgent     │
 │   Agent      │                  │  (strategy)  │                 │ (scoring)    │
 └──────┬───────┘                  └──────┬───────┘                 └──────┬───────┘
        │ CandleEvent                     │                                │ ScoredSignal
        ▼                                 ▼                                ▼
 ┌──────────────┐                  ┌──────────────┐                 ┌──────────────┐
 │  Portfolio   │◀────ExposureReq──┤  RiskAgent   │◀──── SizingReq──┤  Orchestrator│
 │   Agent      │                  │              │                 │              │
 └──────┬───────┘                  └──────┬───────┘                 └──────┬───────┘
        │ AllocationEvent                 │ OrderEvent                     │
        └─────────────────────────────────┴────────────────────────────────┘
                                          ▼
                                   ┌──────────────┐
                                   │  Execution   │──▶ Driver ──▶ Broker/Exchange
                                   │    Agent     │
                                   └──────────────┘
                                          │ FillEvent / RejectEvent
                                          ▼
                              (consumed by Portfolio, Risk, Monitoring, Recovery)
```

## 2. Event Bus

`aether.core.bus.EventBus` is an asyncio pub/sub with:
- topic-based subscriptions
- backpressure-safe bounded queues
- replay hooks (Recovery)
- pluggable backends (in-process default; `RedisStreamsBus`, `NatsBus` ship
  behind the same interface)

## 3. Agent Lifecycle

Each `Agent` implements `start()`, `stop()`, `tick()`, `snapshot()`,
`restore()`. The `Orchestrator` supervises them with exponential-backoff
restart on failure and periodic snapshot dispatch.

## 4. Resilience

- `RecoveryAgent` persists per-agent snapshots to `state/snapshots/`.
- Bus-level replay cursor lets agents resume at the last processed offset.
- Heartbeat missed → agent restarted; persistent failure → circuit opens and
  `KillSwitch` halts new orders.

## 5. Risk Primacy

Every order event passes through `RiskAgent` before reaching `ExecutionAgent`.
Risk runs:
- ATR-based dynamic stop
- Kelly-fraction position sizing (capped)
- Volatility-adjusted exposure
- Drawdown throttle
- Daily loss limit
- Black-Swan kill-switch

Risk *never* asks permission. It has veto authority.

## 6. AI-Native Boundaries

- `FeaturePipeline` transforms ticks/candles into numeric features.
- `SignalScorer` is a model-agnostic interface — linear model today, transformer
  tomorrow.
- `RegimeModel` emits discrete regime labels consumed by the Alpha Engine.

## 7. UI

Streamlit dashboard in `aether/ui/` with jet-black theme and neon-cyan accents.
All charts are Plotly with transparent backgrounds. The UI only reads from
`EventBus` telemetry — it never touches execution directly.
