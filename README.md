# Job Ingestion Demo

A resilient job-listing ingestion pipeline: rotates identity, paces requests,
retries with backoff, and fails over to a secondary source instead of dying
the moment the primary one hiccups.

**Live demo target:** RemoteOK's public API + We Work Remotely's public RSS
feed as fallback — both public, low-risk sources, per the challenge's scope
guardrail. No live LinkedIn/Indeed/Naukri account is touched. The anti-
detection *techniques* (UA rotation, jitter, backoff, session reuse) are
built the way you'd build them for a harder target; they're just pointed at
sources that are safe to hit repeatedly.

## Run locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000 — you'll see a table of ingested listings.
- `GET /jobs` — JSON listing data (supports `?q=` search, `?limit=`)
- `GET /ingest/status` — stats from the last run (source used, count, errors)
- `POST /ingest/trigger` — kick off a run on demand
- `GET /health` — liveness check

The pipeline also runs automatically every ~30 minutes (jittered) via
APScheduler once the app starts.

## Deploy (Render, free tier)

1. Push this repo to GitHub.
2. On Render: New → Web Service → connect the repo. `render.yaml` is
   already set up, or manually set:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Deploy. First load triggers an ingest run automatically.

(Railway/Fly/a VPS work the same way — it's a standard ASGI app, the
`Procfile` covers Heroku-style platforms too.)

## Architecture

```
app/
  config.py     -- source URLs, interval
  ingest.py     -- UA rotation, jitter, retry+backoff, primary->fallback,
                   schema-defensive parsing
  db.py         -- SQLite storage, upsert-based dedup, run history
  scheduler.py  -- periodic background ingestion (jittered interval)
  main.py       -- FastAPI routes + demo HTML page
```

See `DESIGN.md` for the detection-surface / ingestion-strategy / resilience
/ ethical-line write-up the challenge asks for, and `DECISIONS.md` for the
required 1-pager.

## What's NOT done (be upfront about this in the follow-up call)

- No proxy rotation / residential IP pool — single egress IP. Noted as the
  first thing to add for a harder real target (see DECISIONS.md).
- No headless-browser fingerprint spoofing (canvas/WebGL noise, etc.) since
  the demo target is a plain JSON API / RSS feed, not a JS-rendered SPA.
- No CAPTCHA-solving path — deliberately out of scope; see DESIGN.md
  "where you'd stop."
