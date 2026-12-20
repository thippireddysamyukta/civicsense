# Technical Interview Guide — Presenting CivicSense

Use these talking points to explain your architecture, trade-offs, and AI rigor clearly.

## 30-Second Pitch
> "CivicSense is a full-stack civic issue reporting platform built with React, FastAPI, and PostgreSQL/PostGIS. Citizens submit a photo and map pin in under a minute without knowing which municipal department handles it. The core ticketing workflow is decoupled from the AI layer: CV predictions, duplicate detection, and deterministic routing assist human staff with explicit confidence thresholds and audit logs — and if the AI layer fails, tickets still work end to end."

## High-Signal Technical Questions & Answers

**Q: How do you secure anonymous citizen ticket tracking without forcing account registration?**
- Internal primary keys are UUIDs. On creation, the API returns a readable `ticket_code` and a 256-bit random `tracking_token` once. Only the SHA-256 hash is stored in the database and checked with constant-time `hmac.compare_digest`. That prevents IDOR enumeration while keeping reporting under 60 seconds.

**Q: What subtle PostGIS bug did you avoid?**
- Calling `ST_DWithin(geometry, geometry, 50)` in EPSG:4326 measures **50 degrees**, not 50 meters! I used `geography(Point, 4326)` with a GiST index so `ST_DWithin` searches an accurate 50-meter spheroidal radius.

**Q: Why combine spatial distance, `pg_trgm`, and `dHash` for duplicate detection?**
- Each signal covers the others' blind spots: `dHash` catches identical/near-identical reposts (even compressed), while two citizens photographing the same pothole from opposite angles will have different hashes — spatial radius + trigram text overlap catch those. Nothing is auto-merged; admins see the exact breakdown and confirm or dismiss.

**Q: Why didn't you put Redis, Celery, Kafka, or LangGraph in the MVP?**
- Start with the simplest reliable architecture. A DB-tracked prediction job status (`pending → running → completed | failed`) gives observability without extra infrastructure. When traffic justifies horizontal scaling, the enrichment function sits behind a clean boundary ready for Redis/RQ or Celery.

**Q: How do you handle EXIF stripping safely?**
- Calling `ImageOps.exif_transpose()` **before** re-encoding from pixels prevents sideways mobile photos while still stripping 100% of GPS/camera metadata. We also verify magic bytes via Pillow, enforce a chunked 5 MB cap before reading into RAM, and cap pixel count against decompression bombs.

**Q: How do you avoid misleading AI claims?**
- Three ways: (1) Mock mode is visibly badged `Mock AI · mock-v0` in the API and UI; (2) RDD2022 only covers road damage, so garbage/streetlight reports return `confidence=null` rather than invented scores; (3) original user category and AI suggestion are stored separately from canonical overrides so evaluation metrics stay honest.
