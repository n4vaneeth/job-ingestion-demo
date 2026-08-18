from dataclasses import dataclass


@dataclass
class Settings:
    # Primary: RemoteOK's public JSON API. Real listings, and it actually
    # rejects requests without a browser-like User-Agent -- a legit, safe
    # place to demo anti-detection technique without touching a ToS-hostile
    # target like LinkedIn/Naukri.
    PRIMARY_URL: str = "https://remoteok.com/api"

    # Fallback: We Work Remotely's public RSS feed. Kicks in if the primary
    # source blocks us or starts returning malformed/empty data mid-run.
    FALLBACK_URL: str = "https://weworkremotely.com/remote-jobs.rss"

    INGEST_INTERVAL_MINUTES: int = 30
    DB_PATH: str = "jobs.db"


settings = Settings()
