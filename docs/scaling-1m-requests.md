# Scaling Crate to 1M Requests / Day

A practical system-design blueprint showing how Crate's stateless zero-storage architecture scales from a single Docker container to **~1 million requests/day** (~12 req/s average, ~100–200 req/s peak).

## 1. Current Single-Node Bottlenecks
- **In-memory rate limiter** (`RateLimiter`): resets on restart and is per-process (cannot coordinate across multiple replicas).
- **Fixed concurrency semaphore** (`MAX_CONCURRENT_STREAMS`): protects RAM/CPU by returning `503 Retry-After: 5` instead of letting connections pile up and time out.
- **CPU-bound transcoding** (`ffmpeg` → MP3 320k): a single core transcodes only a few concurrent streams comfortably.
- **Single egress IP:** YouTube aggressively throttles/challenges datacenter IPs under high request volume.

## 2. Target Architecture (1M Requests / Day)

```mermaid
flowchart LR
    U[Users] --> CDN[CDN / Edge Cache\nStatic SPA + /api/inspect cache]
    CDN --> LB[Load Balancer]
    LB --> API[Stateless FastAPI Pool\nAuto-scaled]
    API --> REDIS[(Redis\nRate Limit + Metadata Cache)]
    API --> POOL[Streaming Worker Pool\nCPU-sized Containers]
    POOL --> EGRESS[Rotating Egress / Proxy Pool]
    EGRESS --> YT[Spotify / YouTube]
    API -.-> OBS[Metrics / Alerts\nPrometheus + Grafana]
```

## 3. Concrete Scaling Decisions
1. **Cache metadata aggressively (cuts upstream calls by ~80%):**
   - Cache `/api/inspect` (Spotify playlists/tracks) and `/api/search` responses in Redis with a short TTL (e.g., 15–60 min). Trending songs/playlists are hit repeatedly.
2. **Distributed rate limiting & backpressure:**
   - Replace in-memory `RateLimiter` with Redis sliding-window / token-bucket counters.
   - Keep `503 Service Unavailable` + `Retry-After` shedding so overloaded nodes fail fast instead of cascading into timeouts.
3. **Separate API tier from streaming workers:**
   - Keep lightweight metadata/search pods separate from CPU-heavy `yt-dlp` + `ffmpeg` streaming pods.
   - Prefer **zero-transcode passthrough** (Opus/M4A) when users don't explicitly need MP3 320k.
4. **Horizontal scaling & observability:**
   - Expose `active_streams` (already in `/api/health`) and add Prometheus counters (`stream_requests_total`, `stream_errors_total`, `stream_busy_503_total`, p95 time-to-first-byte).
   - Autoscale streaming workers on CPU > 65% and `active_streams / max_concurrent_streams > 0.75`.
5. **Client-side retry with jitter:**
   - Handle HTTP `429` / `503` using `Retry-After` + exponential backoff with random jitter so retries don't stampede recovering servers.
