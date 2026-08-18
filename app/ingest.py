import logging
import random
import time
from datetime import datetime, timezone

import feedparser
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential_jitter, retry_if_exception_type

from .config import settings
from .db import upsert_jobs

logger = logging.getLogger("ingest")

# Rotate across a few realistic desktop/mobile UAs. A single static UA is
# itself a fingerprint -- real bot-detection systems flag "same UA, every
# request, forever" as a signal on its own.
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
]


class IngestResult:
    def __init__(self):
        self.source_used: str | None = None
        self.count: int = 0
        self.errors: list[str] = []
        self.timestamp = datetime.now(timezone.utc).isoformat()


def _headers() -> dict:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://remoteok.com/",
    }


def _jitter_sleep(base: float = 1.0, spread: float = 1.5):
    # Randomized pacing so requests don't land on a robotic fixed cadence.
    time.sleep(base + random.random() * spread)


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential_jitter(initial=1, max=20),
    retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.TransportError, ValueError)),
    reraise=True,
)
def _fetch_remoteok(client: httpx.Client) -> list[dict]:
    resp = client.get(settings.PRIMARY_URL, headers=_headers(), timeout=15)
    resp.raise_for_status()
    data = resp.json()

    # Schema resilience: RemoteOK's first array element is a legal notice,
    # not a job -- and if they ever change their markup/shape further, we
    # want to skip unrecognized rows instead of crashing the whole run.
    listings = [row for row in data if isinstance(row, dict) and row.get("id")]
    if not listings:
        raise ValueError("empty or malformed response from primary source")

    jobs = []
    for row in listings:
        try:
            jobs.append({
                "id": f"remoteok-{row['id']}",
                "source": "remoteok",
                "title": row.get("position") or row.get("title") or "Unknown",
                "company": row.get("company", "Unknown"),
                "location": row.get("location") or "Remote",
                "url": row.get("url") or f"https://remoteok.com/remote-jobs/{row['id']}",
                "tags": ",".join(row.get("tags", [])) if row.get("tags") else "",
                "posted_at": row.get("date", ""),
            })
        except Exception as e:
            # One bad row shouldn't kill the whole batch.
            logger.warning("skipping malformed listing: %s", e)
    return jobs


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=15),
    reraise=True,
)
def _fetch_wwr_fallback(client: httpx.Client) -> list[dict]:
    resp = client.get(settings.FALLBACK_URL, headers=_headers(), timeout=15)
    resp.raise_for_status()
    feed = feedparser.parse(resp.text)
    if not feed.entries:
        raise ValueError("empty fallback feed")

    jobs = []
    for entry in feed.entries:
        jobs.append({
            "id": f"wwr-{entry.get('id', entry.get('link'))}",
            "source": "weworkremotely",
            "title": entry.get("title", "Unknown"),
            "company": entry.get("author", "Unknown"),
            "location": "Remote",
            "url": entry.get("link", ""),
            "tags": "",
            "posted_at": entry.get("published", ""),
        })
    return jobs


def run_ingest() -> IngestResult:
    """Primary -> retry w/ backoff -> fallback -> give up gracefully.
    Never throws; always returns a result the caller can log and display.
    """
    result = IngestResult()
    jobs: list[dict] = []
    with httpx.Client(http2=True) as client:
        _jitter_sleep(0.5, 1.0)
        try:
            jobs = _fetch_remoteok(client)
            result.source_used = "remoteok"
        except Exception as e:
            logger.warning("primary source failed after retries: %s -- falling back", e)
            result.errors.append(f"primary failed: {e}")
            try:
                _jitter_sleep(0.5, 1.0)
                jobs = _fetch_wwr_fallback(client)
                result.source_used = "weworkremotely"
            except Exception as e2:
                logger.error("fallback also failed: %s", e2)
                result.errors.append(f"fallback failed: {e2}")

    if jobs:
        upsert_jobs(jobs)
    result.count = len(jobs)
    return result
