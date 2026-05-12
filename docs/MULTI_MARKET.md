# Multi-Market Trading Guide

AETHER-OMNI trades **crypto, forex, gold, indices, and US stocks** from a
single process. This guide covers how to configure each venue, when to use
paper vs live, and how capital allocation is enforced across markets.

## Supported venues out of the box

| Venue     | Asset classes                          | Paper mode | Live SDK             |
|-----------|----------------------------------------|------------|----------------------|
| Binance   | Crypto spot + USDT-M futures           | built-in   | `python-binance`     |
| Bybit     | Crypto spot + linear perpetuals        | built-in   | `pybit`              |
| MT5       | Forex, Gold (XAU), Indices, CFDs       | built-in   | `MetaTrader5` (Win)  |
| Alpaca    | US equities, ETFs, crypto              | built-in   | `alpaca-py`          |

Every venue implements the same `MarketDataDriver` + `ExecutionDriver`
interface. Strategies, risk, and execution never see broker-specific code.

## Default configuration (`config/aether.yaml`)

```yaml
markets:
  - { name: binance_spot,   driver: binance, capital_pct: 0.35, paper: true, ... }
  - { name: bybit_linear,   driver: bybit,   capital_pct: 0.15, paper: true, ... }
  - { name: mt5_fx_metals,  driver: mt5,     capital_pct: 0.30, paper: true, ... }
  - { name: alpaca_stocks,  driver: alpaca,  capital_pct: 0.20, paper: true, ... }
```

Capital percentages **must sum to ≤ 1.0**. The `MarketRegistry` enforces
this at boot.

## Running in paper mode (default)

```bash
pip install -r requirements.txt
cp .env.example .env
# Generate vault key:
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
# paste into AETHER_VAULT_KEY in .env

make multi              # runs all markets in paper mode
make ui                 # in another terminal — institutional dashboard
```

No broker accounts required. Every venue uses a deterministic simulator.

## Going live on a specific market

Pick a venue, install its SDK, set credentials, flip `paper: false`.

### Binance
```bash
pip install -e '.[binance]'
```
In `.env`:
```
BINANCE_API_KEY=...
BINANCE_API_SECRET=...
BINANCE_TESTNET=true        # keep true until you're certain
```
In `config/aether.yaml`:
```yaml
- name: binance_spot
  driver: binance
  paper: false
```

### Bybit
```bash
pip install -e '.[bybit]'
```
```
BYBIT_API_KEY=...
BYBIT_API_SECRET=...
BYBIT_TESTNET=true
```

### MT5 (Windows only — forex, gold, indices)
```bash
pip install -e '.[mt5]'     # run this on Windows
```
```
MT5_LOGIN=12345678
MT5_PASSWORD=...
MT5_SERVER=ICMarkets-Demo   # or your broker's server
MT5_PATH=C:/Program Files/MetaTrader 5/terminal64.exe
```

### Alpaca (US equities)
```bash
pip install -e '.[alpaca]'
```
```
ALPACA_HOSTED=true
ALPACA_API_KEY=...
ALPACA_API_SECRET=...
```
`paper: true` here = Alpaca's **hosted paper account** (real market data,
no capital risk). `paper: false` = live brokerage.

## Cross-Market Risk — how it protects you

The `CrossMarketRisk` module (invoked inside `RiskAgent`) enforces three
budgets simultaneously before any order is placed:

1. **Per-market cap** — each venue can hold at most `capital_pct * equity`.
2. **Correlation-group cap** — correlated venues share a combined cap.
   In the default config, `binance_spot + bybit_linear` together cannot
   exceed `correlation_group_cap_pct * equity` (60% by default).
3. **Global gross cap** — total notional across all markets must stay
   below `global_gross_cap * equity` (150% by default).

Any order that would breach one of these caps is vetoed and emitted as a
`RISK_VETO` event for observability.

## Install everything at once

```bash
pip install -e '.[all-brokers]'   # all SDKs in one shot
```

## Architecture notes

- One `MarketDataAgent` **per market** — a feed failure on Binance does
  not stop Alpaca ticks from flowing.
- One `AlphaEngine`, `AIAgent`, `RiskAgent`, `ExecutionAgent` **shared**
  across all markets — strategies see a unified world.
- Every event carries a `market` tag in its payload for routing and
  attribution.
- `SmartRouter` maps each order to the driver whose market owns that
  symbol; if multiple drivers can fill it (e.g. BTCUSDT on both Binance
  and Bybit) it picks the one with lowest observed latency.
