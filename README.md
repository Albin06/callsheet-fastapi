# Call Sheet

A tiny call sheet app: enter the shoot day, add scenes and cast, and share a clean, time-ordered sheet that works on a phone. No sign-in.

**Stack:** Python, FastAPI, Postgres (SQLite for local dev), vanilla HTML/JS. Deployed on Vercel.

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload      # http://localhost:8000, stores sheets in ./callsheet.db
pytest
```
Set `DATABASE_URL` to a Postgres connection string to use Postgres locally instead.

## Deploy on Vercel
1. Push this repo to GitHub and import it at vercel.com/new (framework is auto-detected as FastAPI).
2. In the project, add a Postgres database (Storage / Marketplace, e.g. Neon) and make sure `DATABASE_URL` is set for Production.
3. Optional: set `ANTHROPIC_API_KEY` so the paste helper uses Claude. Without it, rule-based parsing is used.
4. Deploy, then open the URL in a private window to check it works without sign-in.

## How it works
- `/` editor. The browser remembers your sheet id and edit token in localStorage.
- `/s/<id>` read-only phone view with one merged schedule in time order, plus print / save as PDF.
- Anyone with the view link can read; editing needs the secret edit token (`X-Edit-Token` header).
- `POST /api/parse` turns pasted text into scenes and cast (rules by default, Claude if a key is set).

## How I used AI
(Write this yourself, honestly: which tool wrote what, and one thing you fixed by hand.)
