# Deployment Guide

## Recommended Low-Cost Portfolio Deployment
- **Database:** Neon / Supabase / Railway PostgreSQL with **PostGIS** and **`pg_trgm`** enabled.
- **Backend API:** Render / Railway / Fly.io deploying `backend/Dockerfile` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
- **Private Media Storage:** Cloudflare R2 or AWS S3 (`STORAGE_BACKEND=s3`, install `.[s3]`).
- **Frontend:** Vercel / Netlify / Cloudflare Pages building `frontend/` with `VITE_API_BASE_URL=https://<your-api>/api/v1`.

## Required Production Environment Variables
```env
APP_ENV=production
APP_DEBUG=false
SECRET_KEY=<generate 48-byte random string>
MEDIA_SIGNING_SECRET=<generate separate 48-byte random string>
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
CORS_ORIGINS=https://your-frontend.example.com
DATABASE_URL=postgresql+psycopg://...
STORAGE_BACKEND=s3
S3_BUCKET_NAME=...
S3_ENDPOINT_URL=...
S3_ACCESS_KEY_ID=...
S3_SECRET_ACCESS_KEY=...
VISION_BACKEND=mock   # Switch to 'yolo' only when weights are hosted and CPU/RAM >= 2 GB
LLM_ENABLED=false
SEED_SYNTHETIC_REPORTS=false
```

## Pre-Launch Checklist
- Run `alembic upgrade head` before starting API workers.
- Confirm `GET /api/v1/health/ready` returns `200` with `database: true`, `postgis: true`, `storage: true`.
- Verify `/api/v1/admin/reports` returns `401` unauthenticated.
- Confirm `CORS_ORIGINS` matches your exact frontend origin (no `*`).
- Leave `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` unset after initial admin creation.
