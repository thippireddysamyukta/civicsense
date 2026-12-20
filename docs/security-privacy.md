# Security & Privacy Controls

## Authentication & Authorization
- **Admin/Ops:** Email + password hashed with **Argon2id** (`pwdlib[argon2]`). Sessions use short-lived HS256 JWTs stored in `HttpOnly`, `SameSite=Lax` cookies (`Secure=true` enforced in production). Failed logins are audited in `audit_logs`.
- **Citizen Guest Tracking (Anti-IDOR):** Internal IDs are UUIDs. Guest submissions return a readable `ticket_code` + a 256-bit random `tracking_token` **once**. Only the SHA-256 hash (`tracking_token_hash`) is persisted in the DB and verified via `hmac.compare_digest`.
- **Public vs. Internal Notes:** `status_events.is_public` strictly filters internal staff notes out of citizen API responses.

## Upload Sanitization Pipeline (`app/services/image_service.py`)
1. Streamed upload byte cap (`MAX_UPLOAD_MB=5` → `413 Payload Too Large`) prevents memory exhaustion.
2. `Image.MAX_IMAGE_PIXELS = 20_000_000` guards against decompression bombs.
3. Magic-byte / header inspection via Pillow — client `Content-Type` and file extensions are ignored.
4. `JPEG` and `PNG` allowlist only.
5. `ImageOps.exif_transpose()` applied **before** re-encoding so mobile photos keep proper orientation while stripping **100%** of EXIF/GPS/camera metadata.
6. Resized to max 1600 px and saved under a random UUID key inside private storage (never exposed as static files).

## Private Media Access
All images stream through `GET /api/v1/media/{id}?exp=...&sig=...`, verified via constant-time HMAC-SHA256 expiration signature with `X-Content-Type-Options: nosniff` and `Cache-Control: private`.

## Responsible AI Guardrails
- **Untrusted Input Isolation:** Optional Gemini prompt wraps citizen text in `<untrusted_report>` tags, truncates to 1000 chars, sets `temperature=0`, disables tool calling, and enforces a strict Pydantic enum schema.
- **No Misleading Predictions:** Mock AI is visibly badged `Mock AI · mock-v0`; unsupported categories return `confidence=null` instead of fabricated scores.
- **Secrets Management:** `Settings` refuses weak/placeholder secrets or wildcard CORS when `APP_ENV=production`.
