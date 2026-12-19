# Changelog

All notable changes to X-CV are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-12-19

Initial production release of the PPE Compliance Detection System.

### Added

- Real-time PPE and fall detection from browser webcams and IP/RTSP camera streams using a trained YOLOv8s model (14 classes, mAP@50 0.784).
- Detection pipeline returning per-object bounding boxes, confidence, violation flags, and annotated JPEG frames via `POST /detect`.
- Event classification (`fall` → `violation` → `compliant`), snapshot persistence, and automatic alert creation on `POST /events`.
- JWT authentication (`/auth/login`, `/auth/me`) with bcrypt password hashing and per-user data scoping across all resources.
- REST API for events, detections, alerts, cameras, statistics, and per-user settings.
- Camera stream manager with background frame capture, reconnection, and start/stop lifecycle; browser webcam workflow.
- Vanilla HTML/CSS/JS dashboard with live detection overlays, alert polling, audio alarm, acknowledgement, searchable history, logs, reports (Chart.js + CSV export), and settings.
- Supabase/PostgreSQL schema in `DBXSCHEMA.sql` with users, cameras, detection_events, detections, alerts, and user_settings.
- Production Docker image, `docker-compose.yml` stack (`app`, `alloy`, `caddy`), Caddy HTTPS reverse proxy, and DuckDNS support.
- AWS EC2 deployment documentation and live deployment at `http://x-cv.duckdns.org/`.
- Observability stack: Prometheus metrics at `/metrics`, OpenTelemetry tracing with OTLP export, structured logging with trace IDs, Grafana Alloy pipeline, and an importable Grafana M/L/T dashboard (`deploy/grafana/x-cv-dashboard.json`).
- Pytest suite with 56 tests covering auth, config, database client, detector, camera manager, and API routes.
- GitHub Actions CI workflow running the test suite on Python 3.12.
- Project documentation: README, security policy, contributing guide, BRD, final report, sprint record, and model training notebook/results.

### Security

- Supabase service-role key is used server-side only and never exposed to the client.
- All API routes except `/health` and `/auth/login` require a valid JWT; every query is scoped by `user_id`.
- Production `/metrics` endpoint is blocked at the reverse proxy.
- Secrets are supplied via untracked `.env` files with example templates in `.env.example` and `deploy/.env.example`.

### Known Limitations

- `NO-Safety Vest` class underperforms due to source dataset imbalance (Recall 0.307, mAP@50 0.238); documented in `training/results_summary.md`.
- Camera stream state is in memory, so the application must run as a single uvicorn worker on a single instance.

[1.0.0]: https://github.com/akashpannala/X-CV/releases/tag/v1.0.0
