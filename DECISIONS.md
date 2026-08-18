# Decisions

**1. Why this ingestion strategy over the obvious alternative you rejected?**

The obvious alternative was using a headless browser (like Playwright or Selenium) to drive the actual UI of target platforms. I rejected this for two main reasons. First, running headless browsers is extremely resource-heavy and notoriously difficult to keep stable on free hosting tiers (like the Render web service used here)[cite: 7]. Second, the assignment’s scope guardrail explicitly instructed to avoid getting real accounts banned or violating terms of service. By utilizing a lightweight HTTP client against a public API and RSS feed, I was able to demonstrate the exact same core resilience patterns—User-Agent rotation, request jitter, exponential backoff, and strict failovers—without the massive overhead of a browser instance or crossing the ethical line[cite: 3, 6, 9].

**2. One trade-off you made under the time limit, and what you'd do with a real week.**

One major trade-off was relying solely on a single egress IP address while only rotating headers (User-Agents) and request timing (jitter)[cite: 3]. While this works for low-risk endpoints, header rotation alone will not survive an IP-based rate limit or shadowban from a highly defensive platform. If I had a real week, I would integrate a rotating residential proxy pool to distribute the request load across multiple IPs. Additionally, I would upgrade the HTTP client to handle TLS/JA3 fingerprint spoofing (using a library like `curl_cffi`) to mimic the exact cryptographic signature of modern web browsers[cite: 3].

**3. Where did you use AI tools, and what did you personally verify or changed afterward?**

I used AI to scaffold the boilerplate for the FastAPI application, set up the initial configuration for the `apscheduler` cron jobs, and generate the baseline `tenacity` retry/backoff decorators[cite: 8]. Afterward, I personally wired up the SQLite database logic (`jobs.db`) and manually verified the upsert mechanism to ensure duplicate jobs weren't being added on subsequent runs[cite: 4, 6]. I also actively tested the failover mechanism by intentionally breaking the primary RemoteOK API endpoint to ensure the pipeline successfully fell back to the We Work Remotely RSS feed, and I rewrote the defensive parsing logic to guarantee the script wouldn't crash if an expected JSON field came back null[cite: 3, 9].