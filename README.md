# API Failure Logging & Monitoring System

> **Stack**: Python (FastAPI) + python-json-logger → FluentBit → Loki → Grafana  
> **Pattern**: Structured JSON logging middleware with automatic failure detection, trace_id propagation, and fully-provisioned Grafana dashboards.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  FastAPI App  (port 8000)                                    │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │  LoggingMiddleware                                      │ │
│  │  • Generates X-Trace-ID (UUID4) per request            │ │
│  │  • Logs JSON to stdout + /app/logs/api-gateway.log     │ │
│  │  • Flags status≥500 or response>2000ms as FAILED       │ │
│  └─────────────────────────────────────────────────────────┘ │
│       /auth/*    /order/*    /payment/*                      │
└───────────────────┬──────────────────────────────────────────┘
                    │ bind-mount ./logs/
                    ▼
       ┌────────────────────┐
       │  FluentBit          │  tails *.log → parses JSON
       └────────┬───────────┘
                │ HTTP /loki/api/v1/push
                ▼
       ┌────────────────────┐
       │  Loki  (port 3100) │  label-based storage (service, level)
       └────────┬───────────┘
                │ LogQL
                ▼
       ┌────────────────────┐
       │ Grafana (port 3000)│  10-panel dashboard + alert rules
       └────────────────────┘
```

---

## Prerequisites

| Tool | Minimum Version |
|---|---|
| Docker | 24.x |
| Docker Compose | v2.x (`docker compose` not `docker-compose`) |

---

## Quickstart

```bash
# 1. Clone / navigate to the project root
cd "api failure logging system"

# 2. Build and start the full stack
docker compose up --build -d

# 3. Verify all containers are healthy (all should show "healthy")
docker compose ps
```

Wait ~30 seconds for Loki to initialize and Grafana to load dashboards.

| Service | URL |
|---|---|
| FastAPI docs | http://localhost:8000/docs |
| FastAPI health | http://localhost:8000/health |
| Loki ready | http://localhost:3100/ready |
| Grafana | http://localhost:3000 (admin / admin) |

---

## Generate Test Traffic

Use the API docs at **http://localhost:8000/docs** or run the following:

```bash
# Auth service — 10% 500 errors, 5% slow
for i in $(seq 1 30); do
  curl -s -o /dev/null http://localhost:8000/auth/verify
  curl -s -o /dev/null -X POST http://localhost:8000/auth/login \
       -H "Content-Type: application/json" \
       -d '{"username":"demo","password":"secret"}'
done

# Order service — 15% 500 errors, 8% slow
for i in $(seq 1 30); do
  curl -s -o /dev/null -X POST http://localhost:8000/order/create \
       -H "Content-Type: application/json" \
       -d '{"item":"widget","quantity":2}'
  curl -s -o /dev/null http://localhost:8000/order/abc123
done

# Payment service — 20% 500 errors, 10% slow
for i in $(seq 1 30); do
  curl -s -o /dev/null -X POST http://localhost:8000/payment/process \
       -H "Content-Type: application/json" \
       -d '{"order_id":"ord-abc","amount":99.99,"currency":"USD"}'
  curl -s -o /dev/null http://localhost:8000/payment/status/pay-xyz
done
```

> **Windows (PowerShell)**:
> ```powershell
> 1..30 | ForEach-Object { Invoke-RestMethod http://localhost:8000/auth/verify }
> 1..30 | ForEach-Object { Invoke-RestMethod -Method POST http://localhost:8000/order/create -ContentType "application/json" -Body '{"item":"widget","quantity":2}' }
> 1..30 | ForEach-Object { Invoke-RestMethod -Method POST http://localhost:8000/payment/process -ContentType "application/json" -Body '{"order_id":"ord-1","amount":50.0,"currency":"USD"}' }
> ```

---

## Viewing Grafana Dashboards

1. Open **http://localhost:3000** → login `admin / admin`
2. Navigate to **Dashboards → API Monitoring → API Monitoring Dashboard**
3. The 10 panels will auto-populate once logs are flowing:

| Panel | What it shows |
|---|---|
| Total API Requests | Request count in selected time window |
| Failed Requests | Status ≥ 500 or response > 2000ms |
| Error Rate % | Gauge — red threshold at 5% |
| Avg Response Time | Mean response time in ms |
| Service Health Status | Per-service failure table |
| Requests per Minute | Real-time rate time-series |
| Error Rate Trend | 5-min rolling error rate per service |
| Response Time Distribution | p50 / p95 / p99 time-series |
| Log Explorer | Filterable log table (use template vars top-left) |
| Failure Analysis | Full trace for a specific trace_id |

### Filtering logs by trace_id

1. Copy a `trace_id` from any API response header (`X-Trace-ID`) or from the Log Explorer panel
2. Paste it into the **Trace ID** variable box at the top of the dashboard
3. The **Failure Analysis** panel shows every log line for that trace across all services

---

## Grafana Alerts

An alert named **HighErrorRate** fires when error rate exceeds **5% for 2+ consecutive minutes**.

- Navigate to **Alerting → Alert rules** to see its state
- The **api-ops-team** contact point is pre-configured (email placeholder: `ops-team@example.com`)
- To enable real email alerts, add the following to your `.env`:

```env
GF_SMTP_ENABLED=true
GF_SMTP_HOST=smtp.gmail.com:587
GF_SMTP_USER=you@gmail.com
GF_SMTP_PASSWORD=yourpassword
GF_SMTP_FROM_ADDRESS=you@gmail.com
```

---

## Plugging the Middleware into an Existing Service

The `LoggingMiddleware` is a standard Starlette middleware — one line to add it to any FastAPI app:

```python
# In your existing FastAPI app
from app.middleware.logging_middleware import LoggingMiddleware

app = FastAPI(...)
app.add_middleware(LoggingMiddleware)   # ← add this line
```

Set these environment variables for your service:

```env
SERVICE_NAME=your-service-name          # appears in every log line
SLOW_RESPONSE_THRESHOLD_MS=2000         # ms above which request is flagged FAILED
LOG_DIR=/app/logs                       # directory FluentBit tail watches
```

Each log line emitted looks like:

```json
{
  "timestamp": "2026-03-10T15:30:00",
  "level": "INFO",
  "service": "api-gateway",
  "endpoint": "/auth/verify",
  "method": "GET",
  "status_code": 200,
  "response_time_ms": 42.7,
  "trace_id": "a3f1bc29-84d2-4e7a-9c1f-1234abcd5678",
  "failed": false,
  "slow_request": false,
  "error_message": ""
}
```

---

## Stopping the Stack

```bash
docker compose down           # stop + remove containers (keeps volumes)
docker compose down -v        # also remove Loki and Grafana volumes
```

---

## Project Structure

```
.
├── app/
│   ├── main.py                          # FastAPI entry point (routers + middleware)
│   ├── middleware/
│   │   └── logging_middleware.py        # ← the core middleware (plug-and-play)
│   └── services/
│       ├── auth_service.py              # /auth/* endpoints
│       ├── order_service.py             # /order/* endpoints
│       └── payment_service.py           # /payment/* endpoints
├── fluent-bit/
│   ├── fluent-bit.conf                  # INPUT(tail) → FILTER → OUTPUT(loki)
│   └── parsers.conf                     # JSON parser
├── loki/
│   └── loki-config.yaml                 # Filesystem storage, 7-day retention
├── grafana/
│   └── provisioning/
│       ├── datasources/loki.yaml        # Loki datasource (auto-provisioned)
│       ├── dashboards/
│       │   ├── dashboard.yaml           # Dashboard provider config
│       │   └── api-monitoring.json      # 10-panel dashboard (auto-provisioned)
│       └── alerting/
│           ├── rules.yaml               # HighErrorRate alert rule
│           └── notification-policy.yaml # Contact point + routing
├── logs/                                # Shared bind-mount (api writes, fluent-bit reads)
├── Dockerfile                           # Multi-stage build, non-root user
├── docker-compose.yml                   # All 4 services with health-check ordering
├── requirements.txt                     # Pinned Python deps
├── .env                                 # Configuration variables
└── README.md
```

---

