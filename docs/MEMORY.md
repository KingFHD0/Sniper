# Memory & Attribution

Every fill is recorded in an append-only **TradeLedger**. The ledger uses
FIFO lot matching to reconstruct round-trips automatically — you never have
to tell the system "this is a close", just record fills.

## Ledger file

`state/trades.csv` — human-readable, inspectable with Excel / `less`:

```
ts_open,ts_close,market,symbol,side,entry,exit,qty,pnl,pnl_pct,strategy,hold_seconds
```

## Attribution views

The `TradeLedger` exposes three cuts out of the box:

```python
portfolio.ledger.by_strategy()   # {"momentum": {"trades": N, "pnl": X, "win_rate": W, ...}}
portfolio.ledger.by_market()     # same shape, keyed by venue
portfolio.ledger.by_symbol()     # same shape, keyed by instrument
portfolio.ledger.total_pnl()     # realized PnL across everything
portfolio.ledger.open_positions()# net open qty per (market, symbol)
```

Each bucket reports: `trades, wins, losses, pnl, gross_win, gross_loss,
win_rate, profit_factor`.

## Feeds the brain

The Ensemble strategy uses recent win-rates to re-weight voters. The
ledger is the long-term source of truth behind those short-window
adaptive weights — restart-safe and inspectable.
