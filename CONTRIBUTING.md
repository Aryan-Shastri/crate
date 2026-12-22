# Contributing to Crate

Thank you for contributing to Crate.

## Local Setup

1. Backend (Python 3.12+ and FFmpeg on `PATH`):
   ```bash
   cd backend
   python -m venv .venv
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
2. Frontend (Node.js 20+):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Before Opening a PR

- Run backend tests: `cd backend && pytest -v`
- Verify frontend types and production build: `cd frontend && npm run build`
- Keep changes minimal and consistent with Crate's zero-storage architecture (do not persist user audio files or download history on the server).
- Follow existing UI discipline: neutral graphite palette, `lucide-react` icons (no emojis), sentence case labels, and `prefers-reduced-motion` support.
