# CivicSense — AI-Assisted Civic Issue Reporting & Resolution Tracking

CivicSense is a full-stack smart-city MVP built to reduce friction in reporting local civic issues (potholes, overflowing bins, broken streetlights, water leaks) and help simulated municipal operations teams triage, verify, deduplicate, and track tickets from submission to resolution.

> **Important Scope Notice:** This is a **portfolio MVP / simulated municipal portal**. It has **no live government integration**, **no emergency dispatch**, and clearly separates **Mock AI (`mock-v0`)** from **Real CV (`yolo-rdd2022`)** inference.

---

## Key Highlights
- **<60s Mobile-First Citizen Reporting:** Choose category → upload photo (JPEG/PNG) → confirm GPS/draggable Leaflet pin → receive ticket ID + private tracking link immediately.
- **Core Workflow Isolated from AI:** AI inference failures or low-confidence scores never block submissions or corrupt tickets.
- **PostGIS + Text + Perceptual Hash Duplicate Detection:** Uses `geography(Point, 4326)` `ST_DWithin` (exact meters), `pg_trgm` text similarity, and 64-bit `dHash` image comparison — surfaces reviewable candidates with transparent match reasons and **never auto-merges**.
- **Security & Privacy First:** Argon2id password hashing, HttpOnly JWT sessions, SHA-256 hashed guest tracking tokens (prevents IDOR), HMAC-signed private media URLs, magic-byte image validation, EXIF orientation-before-strip, decompression-bomb guard, rate limiting, and explicit status-transition state machine.
- **Audited Human-in-the-Loop Triage:** Original citizen category and AI suggestion are preserved separately from canonical category edits so evaluation data is never overwritten.

---

## Quick Start (Recommended: Docker Compose)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
```
Edit `.env` and set strong local values for `SECRET_KEY`, `MEDIA_SIGNING_SECRET`, `POSTGRES_PASSWORD`, and `SEED_ADMIN_PASSWORD`.

### 2. Start Services
```powershell
docker compose up --build
```
This automatically:
1. Starts **PostgreSQL 16 + PostGIS** with healthcheck
2. Runs **Alembic migrations** (`alembic upgrade head`)
3. Runs the idempotent **seed script** (5 departments, env-configured demo admin, clearly labeled Hyderabad `synthetic_seed` tickets)
4. Starts **FastAPI** (`http://localhost:8000/api/v1/docs`) and **React/Vite** (`http://localhost:5173`)

### 3. Access the App
- **Citizen Portal:** http://localhost:5173
- **Ticket Tracker:** http://localhost:5173/track
- **Admin Demo Portal:** http://localhost:5173/admin (sign in with `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` from `.env`)
- **OpenAPI / Swagger Docs:** http://localhost:8000/api/v1/docs

---

## Running Tests & Evaluations

### Backend
```powershell
cd backend
python -m pytest
python scripts/evaluate_routing.py
ruff check app tests scripts
```

### Frontend
```powershell
cd frontend
npm run typecheck
npm run build
npm run test:e2e
```

---

## AI / Computer Vision Modes

| Mode | Env Var | Behavior | Label in UI |
|---|---|---|---|
| **Mock (Default)** | `VISION_BACKEND=mock` | Deterministic simulation for fast local dev & CI; honestly reports unsupported categories with `null` confidence. | `Mock AI · mock-v0` |
| **Real YOLO (Optional)** | `VISION_BACKEND=yolo` | Runs Ultralytics YOLO fine-tuned on **RDD2022 road damage only** (`D00`, `D10`, `D20`, `D40`). Requires weights at `YOLO_MODEL_PATH` and `pip install ".[ml]"`. | `Real CV · rdd2022-...` |

> **License Note:** Ultralytics YOLO is licensed under **AGPL-3.0**. The CV layer sits behind `app/adapters/vision/base.py` so Apache-2.0/MIT models (e.g., RT-DETR/YOLOX) can be swapped in cleanly if closed-source commercial deployment is required.

---

## Documentation
- [Architecture & Trade-Offs](docs/architecture.md)
- [Security & Privacy Model](docs/security-privacy.md)
- [Known Limitations](docs/limitations.md)
- [Deployment Guide](docs/deployment.md)
- [Technical Interview Walkthrough](docs/interview-guide.md)
- [ML Training Workspace (RDD2022)](ml/README.md)
