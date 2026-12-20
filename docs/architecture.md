# CivicSense Architecture

## Core Design Principle
Keep the **AI/ML layer strictly decoupled** from the **core complaint ticketing workflow**.

1. **Presentation Layer (`frontend/`)**: React 18 + TypeScript + Vite + Tailwind CSS + Leaflet/OpenStreetMap. Organized by feature (`citizen`, `admin`, `map`, `auth`).
2. **API Layer (`backend/app/api/v1/`)**: FastAPI REST endpoints under `/api/v1` with Pydantic v2 validation, structured JSON errors, request ID correlation, and role/token authorization dependencies.
3. **Domain Service Layer (`backend/app/services/`)**: Pure business logic (`image_service`, `workflow_service`, `routing_service`, `duplicate_service`, `report_service`) isolated from HTTP details for high unit testability.
4. **Adapter Layer (`backend/app/adapters/`)**: Swappable `Protocol` interfaces:
   - `StorageBackend` → `LocalStorageBackend` (MVP private volume) or `S3StorageBackend` (R2/S3/MinIO)
   - `VisionModelAdapter` → `MockVisionAdapter` (default) or `YoloRddVisionAdapter` (optional)
   - `GeminiTextAssistAdapter` → strictly disabled by default (`LLM_ENABLED=false`)
5. **Persistence Layer**: PostgreSQL 16 + PostGIS (`geography(Point, 4326)` with GiST index) + `pg_trgm` (GIN trigram index).

## Key Engineering Decisions
- **Why `geography(Point, 4326)` instead of `geometry`?** On SRID 4326, `ST_DWithin(geometry, geometry, 50)` searches **50 degrees** (~5,500 km), not 50 meters. `geography` computes accurate spheroidal distances in **meters**.
- **Why submit-then-enrich?** Returning `201 Created` immediately after saving the sanitized photo & report guarantees flaky mobile networks or slow CPU inference never lose a citizen's complaint. Prediction state is tracked in PostgreSQL (`pending → running → completed | failed`) so jobs are observable and retryable.
- **Why preserve `user_category` separately from `category` and `ai_suggested_category`?** Admin overrides update canonical `category` and append an `audit_logs` record without destroying original labels needed to evaluate model precision/recall later.
- **Why no Redis/Celery in MVP?** A single-instance FastAPI deployment with DB-tracked prediction jobs is dramatically simpler to run and debug. When scaling horizontally to multiple workers, the `run_report_enrichment` function can be moved behind Redis/RQ or Celery with minimal changes.
