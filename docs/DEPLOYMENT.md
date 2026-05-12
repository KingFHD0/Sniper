# AETHER-OMNI Deployment

## Local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
make ui       # dashboard
make run      # orchestrator
```

## Docker Compose

```bash
docker compose -f deploy/docker-compose.yml up --build
```

Services:
- `aether-core`    — orchestrator (agents)
- `aether-ui`      — Streamlit dashboard behind Nginx
- `redis`          — event bus transport + cache
- `postgres`       — time-series + trade journal
- `nginx`          — TLS termination, reverse proxy

## Kubernetes

Manifests in `deploy/k8s/` cover Deployment, Service, and HPA for the core and
UI, plus a PersistentVolumeClaim for `state/`. Horizontal scaling is safe:
agents are idempotent and bus-coordinated.

## VPS (Ubuntu 22.04)

```bash
sudo apt update && sudo apt install -y python3.11 python3.11-venv docker.io docker-compose
git clone <repo> && cd Sniper
cp .env.example .env   # edit
docker compose -f deploy/docker-compose.yml up -d --build
```

Systemd unit `deploy/systemd/aether.service` provides auto-restart on reboot.

## Observability

- Structured JSON logs via `structlog` → stdout → aggregator
- Prometheus metrics on `:9090/metrics` (MonitoringAgent)
- Grafana dashboards in `deploy/grafana/` (latency, risk, PnL, regime)
