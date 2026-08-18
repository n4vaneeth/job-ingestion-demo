import logging

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from .db import init_db, last_run, list_jobs
from .scheduler import run_and_log, start_scheduler

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Acdyon Job Ingestion Demo")


@app.on_event("startup")
def startup():
    init_db()
    start_scheduler()
    run_and_log()  # run once immediately so the demo isn't empty on first load


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ingest/status")
def ingest_status():
    return last_run() or {"status": "no runs yet"}


@app.post("/ingest/trigger")
def trigger():
    """Manually kick off a run -- handy for the demo/follow-up call."""
    return run_and_log().__dict__


@app.get("/jobs")
def jobs(limit: int = 50, q: str | None = Query(default=None)):
    return list_jobs(limit=limit, query=q)


@app.get("/", response_class=HTMLResponse)
def index():
    rows = list_jobs(limit=50)
    run = last_run() or {}
    items = "".join(
        f"<tr><td>{r['title']}</td><td>{r['company']}</td><td>{r['location']}</td>"
        f"<td><a href='{r['url']}' target='_blank'>view</a></td><td>{r['source']}</td></tr>"
        for r in rows
    ) or "<tr><td colspan='5'>No listings yet -- trigger a run at POST /ingest/trigger</td></tr>"

    return f"""
    <html><head><title>Job Ingestion Demo</title>
    <style>
      body {{ font-family: system-ui, sans-serif; margin: 2rem; background:#0b0b0f; color:#eaeaea; }}
      table {{ width: 100%; border-collapse: collapse; }}
      th, td {{ padding: 8px 12px; border-bottom: 1px solid #2a2a33; text-align: left; font-size: 14px; }}
      th {{ color:#9a9aa5; font-weight: 600; }}
      a {{ color: #7dd3fc; }}
      .meta {{ color:#9a9aa5; margin-bottom: 1rem; font-size: 13px; }}
      h1 {{ font-size: 20px; }}
    </style></head>
    <body>
      <h1>Job Ingestion Demo</h1>
      <p class="meta">Last run &mdash; source: {run.get('source_used')} &middot; count: {run.get('count')} &middot; at: {run.get('run_at')}</p>
      <table><tr><th>Title</th><th>Company</th><th>Location</th><th>URL</th><th>Source</th></tr>{items}</table>
    </body></html>
    """
