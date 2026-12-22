# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability (SSRF bypass, path traversal, command injection, or resource-exhaustion issue), please open a private security advisory on GitHub instead of a public issue.

## Security Design Notes

- **Zero server persistence:** audio streams pipe through memory straight to the client; no user files or download histories are stored on disk.
- **URL allowlist:** `/api/inspect` accepts only `https://` URLs matching explicit Spotify and YouTube Music/YouTube hosts, rejecting raw IP addresses.
- **Filename sanitization:** output filenames strip path separators, control characters, and reserved OS characters before headers or ZIP entries are written.
- **Bounded concurrency:** `MAX_CONCURRENT_STREAMS` and per-IP rate limiting protect self-hosted deployments from resource exhaustion.
