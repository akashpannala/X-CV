# X-CV — PPE Compliance Detection System

[![Live Demo](https://img.shields.io/badge/Live%20Demo-x--cv.duckdns.org-success?style=for-the-badge&logo=googlechrome&logoColor=white)](http://x-cv.duckdns.org/)
[![Release](https://img.shields.io/github/v/release/akashpannala/X-CV?style=for-the-badge)](https://github.com/akashpannala/X-CV/releases)
[![CI](https://github.com/akashpannala/X-CV/actions/workflows/ci.yml/badge.svg)](https://github.com/akashpannala/X-CV/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](requirements.txt)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-FF6F00?style=for-the-badge)](https://docs.ultralytics.com/)
[![Deployed on AWS](https://img.shields.io/badge/Deployed%20on-AWS%20EC2-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)](http://x-cv.duckdns.org/)

> **Real-time PPE compliance and fall detection for live camera feeds**, powered by YOLOv8, FastAPI, and Supabase — deployed on AWS EC2 with HTTPS, Prometheus metrics, and OpenTelemetry tracing.

**Live application:** **http://x-cv.duckdns.org/** (Caddy serves the production instance over HTTPS; the HTTP URL redirects automatically.)

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Detection Model](#detection-model)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Deployment on AWS](#deployment-on-aws)
- [Observability](#observability)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [Environment Variables](#environment-variables)
- [Testing](#testing)
- [Documentation](#documentation)
- [Release History](#release-history)
- [License](#license)

---

## Overview

Manual PPE (Personal Protective Equipment) checks are slow, inconsistent, and cannot cover every worker or camera at once. **X-CV** automates this using YOLOv8 object detection on live CCTV/video feeds and browser webcams. The system identifies PPE compliance and violations, detects falls, persists incidents to Supabase, triggers real-time alerts, and provides a web dashboard for monitoring, auditing, and reporting.

**Workflow:**

```
Live feed → Frame capture → YOLOv8 detection → PPE / fall analysis
         → Violation check → Snapshot & event logging (Supabase)
         → Alert generation → Dashboard display & reporting
```

**Project goals and guarantees:**

- Alert latency under 5 seconds, with support for multiple concurrent streams
- 99%+ target uptime on a hardened single-instance deployment
- Scalable to new cameras, users, and sites without redesign
- Bcrypt-hashed passwords and JWT-secured API access on every endpoint
- Responsive dashboard for desktop, tablet, and mobile

**Out of scope:** face recognition, worker identity tracking, camera installation, and PPE quality assessment.

---

## Features

- **Real-time detection** from browser webcams or IP/RTSP camera streams
- **14-class detection** covering Person, Hardhat, Safety Vest, Gloves, Goggles, Mask, Ladder, Safety Cone, Fall-Detected, and five explicit `NO-*` violation classes
- **Event classification** into `fall`, `violation`, or `compliant` (priority: fall → violation → compliant)
- **Fall detection** with emergency alerts
- **Snapshot capture** and event logging for every incident
- **Dashboard alerts** with alarm sound and acknowledgement workflow
- **Searchable history** by camera, date, and violation type
- **Reports** with charts and CSV export
- **JWT authentication** and per-user data isolation
- **User settings** for configurable violation classes and alert toggles
- **Camera management** (add, edit, start/stop, delete)
- **Full observability**: Prometheus metrics, structured logs, distributed traces, and a bundled Grafana dashboard
- **Production deployment**: Docker Compose on AWS EC2 with Caddy automatic HTTPS and Grafana Alloy

---

## Architecture

```mermaid
flowchart LR
    subgraph Client["Browser"]
        CAM[Webcam / Dashboard]
        PAGES[History · Logs · Reports · Settings]
    end

    subgraph EC2["AWS EC2 (Ubuntu 24.04)"]
        CADDY["Caddy\nHTTPS · reverse proxy"]
        APP["FastAPI app\n(YOLOv8 + OpenCV, 1 worker)"]
        MODELS[("models/best.pt\nfallback last.pt")]
        ALLOY["Grafana Alloy\nmetrics · logs · traces"]
    end

    DB[("Supabase\nPostgREST / PostgreSQL")]
    GRAFANA["Grafana Cloud\nPrometheus · Loki · Tempo"]

    CAM -->|HTTPS| CADDY
    PAGES -->|HTTPS| CADDY
    CADDY --> APP
    APP --> MODELS
    APP -->|REST| DB
    ALLOY -->|scrape /metrics, Docker logs, OTLP| APP
    ALLOY -->|remote write| GRAFANA
```

**Design notes:**

- Camera stream state is held in memory, so the app runs as a **single uvicorn worker on a single instance**.
- All database calls go through the backend using the Supabase **service-role key**, which never reaches the browser.
- The frontend is static HTML/CSS/JS served by FastAPI; every data call is a JWT-authenticated request to the API.

---

## Detection Model

- **Architecture:** YOLOv8s (Ultralytics)
- **Training:** Kaggle notebook, Tesla T4 GPU, 60 epochs, 640×640, batch 16
- **Dataset:** [PPE Dataset YOLOv8 (Kaggle)](https://www.kaggle.com/datasets/shlokraval/ppe-dataset-yolov8) — 30,765 train / 8,814 validation images, 14 classes
- **Weights:** `models/best.pt` (tracked in git), fallback `models/last.pt`, overridable with `MODEL_PATH`

### Classes and violation logic

| ID | Class | Violation by default |
|---|---|---|
| 0 | Fall-Detected | — (produces `fall` event) |
| 1 | Gloves | No |
| 2 | Goggles | No |
| 3 | Hardhat | No |
| 4 | Ladder | No |
| 5 | Mask | No |
| 6 | NO-Gloves | **Yes** |
| 7 | NO-Goggles | **Yes** |
| 8 | NO-Hardhat | **Yes** |
| 9 | NO-Mask | **Yes** |
| 10 | NO-Safety Vest | **Yes** |
| 11 | Person | No |
| 12 | Safety Cone | No |
| 13 | Safety Vest | No |

Violation class IDs are configurable per user via `PATCH /settings` (default `{6, 7, 8, 9, 10}`). An event is labelled `fall` if any fall is detected, otherwise `violation` if any configured violation class appears, otherwise `compliant`.

### Performance summary

| Metric | Score |
|---|---|
| Precision | 0.708 |
| Recall | 0.843 |
| mAP@50 | 0.784 |
| mAP@50-95 | 0.513 |

Full per-class metrics and training notes: [`training/results_summary.md`](training/results_summary.md).

**Known limitation:** `NO-Safety Vest` is the clear underperformer (Recall 0.307, mAP@50 0.238) due to severe class imbalance in the source dataset — 189 images / 361 instances versus up to 8,952 instances for other classes. This is a documented data limitation, not a pipeline defect; the other 13 classes perform well.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript, Chart.js |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic |
| AI/ML | YOLOv8s (Ultralytics), PyTorch, OpenCV, NumPy |
| Database | Supabase (PostgreSQL + PostgREST), accessed server-side |
| Auth | JWT (python-jose), bcrypt (passlib) |
| Observability | Prometheus, OpenTelemetry (OTLP), Grafana Alloy → Grafana Cloud (LGTM) |
| Deployment | Docker, Docker Compose, Caddy, DuckDNS, AWS EC2 |
| CI / Testing | GitHub Actions, pytest, pytest-httpx |

---

## Project Structure

```text
X-CV/
├── backend/
│   ├── auth.py              # Login endpoint, bcrypt verification, JWT issue/decode
│   ├── camera_manager.py    # In-memory RTSP/IP camera stream registry
│   ├── config.py            # Pydantic settings loaded from backend/.env
│   ├── db.py                # Supabase PostgREST client (httpx)
│   ├── detector.py          # YOLOv8 loading, inference, event typing, annotation
│   ├── main.py              # FastAPI app, routes, static frontend mount, lifespan
│   ├── observability.py     # Prometheus metrics, OTel tracing, structured logging
│   └── test/                # Pytest suite (56 tests)
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_camera_manager.py
│       ├── test_config.py
│       ├── test_db.py
│       ├── test_detector.py
│       └── test_main.py
├── frontend/
│   ├── css/style.css
│   ├── js/
│   │   ├── auth-guard.js    # Session guard / redirect
│   │   ├── dashboard.js     # Webcam loop, detect, alerts, alarms
│   │   ├── history.js
│   │   ├── logs.js
│   │   ├── reports.js
│   │   ├── settings.js
│   │   └── supabase-db.js   # API wrapper (JWT attach, 401 handling)
│   ├── index.html           # Live dashboard
│   ├── login.html
│   ├── history.html
│   ├── logs.html
│   ├── reports.html
│   └── settings.html
├── models/
│   ├── best.pt              # Trained YOLOv8s weights (60 epochs)
│   ├── last.pt              # Fallback weights
│   └── modeltesting.ipynb
├── training/
│   ├── ppe-compliance-model-train.ipynb
│   └── results_summary.md
├── deploy/
│   ├── Caddyfile            # HTTPS reverse proxy
│   ├── .env.example         # Caddy/DuckDNS + Grafana Cloud variables
│   ├── alloy/config.alloy   # Scrapes app/host metrics, Docker logs, OTLP traces
│   └── grafana/x-cv-dashboard.json  # Importable M/L/T Grafana dashboard
├── docs/
│   ├── SPRINT_RECORD.md
│   ├── PPE_Compliance_BRD.pdf
│   ├── PPE Compliance Final Report.pdf
│   └── ...
├── .github/workflows/ci.yml # CI: pytest on Python 3.12
├── DBXSCHEMA.sql            # Database schema
├── Dockerfile
├── docker-compose.yml       # app + alloy + caddy
├── requirements.txt
├── run.sh / runx.sh         # Local launch scripts
├── CHANGELOG.md
├── SECURITY.md
├── CONTRIBUTING.md
└── LICENSE
```

---

## Getting Started

### 1. Prerequisites

- Python 3.12+
- A Supabase project with tables created from [`DBXSCHEMA.sql`](DBXSCHEMA.sql)
- At least one user row seeded in `users` with a bcrypt password hash (there is no public registration endpoint)

### 2. Clone and configure

```bash
git clone https://github.com/akashpannala/X-CV.git
cd X-CV
cp .env.example backend/.env
```

Fill in `backend/.env`:

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-role-key
JWT_SECRET=change-me-to-a-random-secret-key-in-production
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
```

The service-role key is used server-side only — never expose it to the browser. Model weights are tracked in the repository; optionally replace them or set `MODEL_PATH`.

To seed a user (example):

```python
from backend.auth import hash_password
print(hash_password("your-password"))
# Insert into users(username, password_hash) via Supabase SQL editor or REST
```

### 3. Run locally

**Linux / macOS:**

```bash
./run.sh
```

**Windows:**

```bash
./runx.sh
```

Or manually:

```bash
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open the dashboard at **http://localhost:8000** and API docs at **http://localhost:8000/docs**.
Use `localhost` rather than a raw IP for browser webcam access; HTTPS is required for webcams on non-localhost hosts.

---

## Deployment on AWS

The production instance is deployed on **AWS EC2** behind Caddy with automatic HTTPS and DuckDNS, and is available at **http://x-cv.duckdns.org/**.

### Reference topology

- **Compute:** AWS EC2, Ubuntu 24.04 (recommended `t3.large`, 30 GB gp3, Elastic IP)
- **Security group:** `22` from your IP only; `80` and `443` from anywhere; **do not expose 8000**
- **DNS:** DuckDNS subdomain with an A record to the Elastic IP (remove stale AAAA records)
- **Runtime:** Docker Compose with three services — `app`, `alloy`, `caddy`
- **Persistence:** Supabase (managed PostgreSQL)
- **TLS:** Caddy automatic certificates via ACME

### Steps

1. **Install Docker on EC2** (Ubuntu 24.04):

   ```bash
   sudo apt update
   sudo apt install -y ca-certificates curl git
   sudo install -m 0755 -d /etc/apt/keyrings
   curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
   sudo chmod a+r /etc/apt/keyrings/docker.gpg
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
   sudo apt update
   sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
   sudo usermod -aG docker "$USER"
   newgrp docker
   ```

2. **Clone and configure secrets:**

   ```bash
   git clone https://github.com/akashpannala/X-CV.git
   cd X-CV
   scp -i /path/to/key.pem backend/.env ubuntu@<elastic-ip>:~/X-CV/backend/.env
   chmod 600 backend/.env

   cp deploy/.env.example deploy/.env
   nano deploy/.env   # set DOMAIN, ACME_EMAIL, and Grafana Cloud credentials
   chmod 600 deploy/.env
   ```

   Model weights (`models/best.pt`, `models/last.pt`) are tracked in git and cloned automatically; they are mounted read-only into the app container. To update them:

   ```bash
   scp -i /path/to/key.pem models/best.pt ubuntu@<elastic-ip>:~/X-CV/models/best.pt
   ```

3. **Start the stack:**

   ```bash
   docker compose --env-file deploy/.env up -d --build
   docker compose --env-file deploy/.env ps
   docker compose --env-file deploy/.env logs -f caddy
   ```

4. **Verify:**

   ```bash
   curl -I https://x-cv.duckdns.org
   curl https://x-cv.duckdns.org/health
   ```

   Then open `https://x-cv.duckdns.org` in a browser. HTTPS is required for browser webcam access.

5. **Updating an existing deployment:**

   ```bash
   git pull
   docker compose --env-file deploy/.env up -d --build
   ```

> The container image can also be pulled from `ghcr.io/akashpannala/x-cv:1.0.0`; mount `./models` into `/app/models:ro` as `docker-compose.yml` does so the weights are available.

---

## Observability

The app ships with production-grade telemetry that degrades gracefully when optional packages or env vars are absent.

- **Metrics:** Prometheus endpoint at `/metrics` (blocked at Caddy in production). Custom series include `app_detect_requests_total`, `app_detect_inference_seconds`, `app_detection_events_total`, `app_alerts_total`, `app_camera_active`, `app_camera_operations_total`, `app_auth_logins_total`, and `app_db_errors_total`, plus FastAPI HTTP metrics.
- **Logs:** Structured app logs with trace/span IDs; Docker container logs collected by Grafana Alloy.
- **Traces:** OpenTelemetry spans for the detection pipeline (`detect.pipeline`) and outbound HTTP calls, exported via OTLP gRPC to Alloy and on to Grafana Cloud Tempo.
- **Alloy pipeline:** [`deploy/alloy/config.alloy`](deploy/alloy/config.alloy) scrapes app metrics and host metrics, tails Docker logs to Loki, and batches OTLP traces to Tempo.
- **Grafana dashboard:** [`deploy/grafana/x-cv-dashboard.json`](deploy/grafana/x-cv-dashboard.json) is an importable metrics/logs/traces dashboard.

Set `OBSERVABILITY_ENABLED=false` to disable all telemetry setup.

---

## API Reference

All endpoints except `GET /health` and `POST /auth/login` require `Authorization: Bearer <token>` and are scoped to the authenticated user. Interactive docs: `/docs`.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Liveness probe |
| POST | `/auth/login` | Authenticate and receive a JWT |
| GET | `/auth/me` | Current user profile |
| POST | `/detect` | Run YOLO on an uploaded image (`file`) or active camera frame (`camera_id`); returns detections + annotated JPEG |
| POST | `/events` | Persist an event with detections; auto-creates alerts per settings |
| GET | `/events` | List events (`limit`, `event_type`, `date_start`, `date_end`) |
| GET | `/events/{event_id}` | Event with its detections |
| GET | `/detections` | Recent detections with event metadata |
| GET | `/stats` | Dashboard counters (total, compliant, violation, fall, today, unresolved) |
| GET | `/alerts` | List alerts (`limit`, optional `event_id`) |
| PATCH | `/alerts/{alert_id}/ack` | Acknowledge an alert |
| GET | `/cameras` | List cameras |
| POST | `/cameras` | Create a camera |
| PUT | `/cameras/{camera_id}` | Update camera name/url |
| DELETE | `/cameras/{camera_id}` | Delete camera (history preserved) |
| POST | `/cameras/{camera_id}/start` | Start an IP/RTSP stream |
| POST | `/cameras/{camera_id}/stop` | Stop a stream |
| GET | `/cameras/active` | Cameras with active status |
| POST | `/webcam/start` | Count browser webcam start operation |
| POST | `/webcam/stop` | Count browser webcam stop operation |
| GET | `/settings` | Get user settings |
| PATCH | `/settings` | Update violation classes and alert toggles |
| GET | `/metrics` | Prometheus metrics (local/internal) |

---

## Database Schema

Defined in [`DBXSCHEMA.sql`](DBXSCHEMA.sql):

- **`users`** — `id`, `username` (unique), `password_hash`, `full_name`, `created_at`
- **`cameras`** — `id`, `user_id` → `users`, `name`, `url`, `created_at`
- **`detection_events`** — `id`, `user_id` → `users`, `camera_id` → `cameras`, `camera_name`, `event_type` (`compliant` / `violation` / `fall`), `snapshot`, `detected_at`
- **`detections`** — `id`, `event_id` → `detection_events`, `class_id`, `class_name`, `confidence`, `bbox_x1/y1/x2/y2`, `is_violation`
- **`alerts`** — `id`, `user_id` → `users`, `event_id` → `detection_events`, `alert_type` (`violation` / `fall`), `message`, `acknowledged`, `created_at`
- **`user_settings`** — `id`, `user_id` → `users` (unique), `violation_class_ids` (default `{6,7,8,9,10}`), `alert_on_violation`, `alert_on_fall`, `created_at`, `updated_at`

Deleting a camera first sets `detection_events.camera_id` to `NULL`, preserving historical events with their stored `camera_name`.

---

## Environment Variables

### Application (`backend/.env`)

| Variable | Description | Required |
|---|---|---|
| `SUPABASE_URL` | Supabase project URL | Yes |
| `SUPABASE_SERVICE_KEY` | Service-role key (server-side only) | Yes |
| `SUPABASE_ANON_KEY` | Public anon key | Yes |
| `JWT_SECRET` | Secret for signing JWTs (32+ chars) | Yes |
| `JWT_ALGORITHM` | JWT algorithm (default `HS256`) | No |
| `JWT_EXPIRE_MINUTES` | Access token expiry in minutes (default `60`) | No |
| `MODEL_PATH` | YOLO weights path (default `models/best.pt`, falls back to `last.pt`) | No |
| `OBSERVABILITY_ENABLED` | Set `false` to disable metrics/tracing/logging setup | No |
| `LOG_LEVEL` | Logging level (default `INFO`) | No |
| `OTEL_SERVICE_NAME` | OpenTelemetry service name (default `x-cv`) | No |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | OTLP gRPC endpoint (unset disables tracing) | No |
| `OTEL_EXPORTER_OTLP_INSECURE` | Allow insecure OTLP transport (default `true`) | No |
| `DEPLOYMENT_ENV` | Deployment environment attribute (default `prod`) | No |

### Deployment (`deploy/.env`)

| Variable | Description |
|---|---|
| `DOMAIN` | DuckDNS subdomain (e.g. `x-cv.duckdns.org`) |
| `ACME_EMAIL` | Email for Caddy ACME certificate registration |
| `GRAFANA_CLOUD_*` | Grafana Cloud remote-write URLs, usernames, and API token |

Copy from [`.env.example`](.env.example) and [`deploy/.env.example`](deploy/.env.example). Never commit real `.env` files.

---

## Testing

```bash
./venv/bin/python -m pytest backend/test -q
```

The suite contains **56 tests** covering auth, config, database client, detector, camera manager, and API routes, using `pytest-httpx` to mock Supabase. CI runs the same suite on every push and pull request via [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## Documentation

- [Product Requirements / BRD](docs/PPE_Compliance_BRD.pdf)
- [Final Report](docs/PPE%20Compliance%20Final%20Report.pdf)
- [Sprint Record](docs/SPRINT_RECORD.md)
- [Model Training Notebook](training/ppe-compliance-model-train.ipynb)
- [Training Results & Analysis](training/results_summary.md)
- [Changelog](CHANGELOG.md)
- [Security Policy](SECURITY.md)
- [Contributing Guide](CONTRIBUTING.md)

---

## Release History

- **v1.0.0** — Initial production release: live PPE/fall detection, JWT-secured API, dashboard, reporting, AWS EC2 deployment with HTTPS, and full observability stack. See [CHANGELOG.md](CHANGELOG.md) and [Releases](https://github.com/akashpannala/X-CV/releases).

This project is considered **complete** at v1.0.0; the live demo and release artifacts are maintained as a finished reference deployment.

---

## License

Released under the [MIT License](LICENSE) © 2026 X-CV Contributors.
