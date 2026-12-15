# BriefReady

**Evidence-backed client-request analyzer, risk assessor, and scope-change tracker for freelancers and small teams.**

- **Live Deployment:** https://briefready-jmpz.onrender.com/
- **GitHub Repository:** https://github.com/bapanapallijoshitha/brief-read

## Overview

BriefReady transforms unstructured client messages and follow-up replies into quote-verified briefs, prioritized clarification questions, risk reports, checklists, and tracked scope-change decisions without inventing missing details.

Every **Confirmed** or **Unclear** item is verified in Python code against an exact single-message quote span (`backend/app/quote_verifier.py`). Model-supplied `verified` flags are ignored. Unverified model items are downgraded to **Assumption** (`quote not verified`) and withheld from the brief; unstated details remain **Missing** / **To be confirmed**.

## Prerequisites

- **Python** 3.12+ (tested locally on Python 3.14.6; Docker image uses `python:3.12-slim`)
- **Node.js** 20+ and **npm**
- Optional for browser CDP tests: **Google Chrome** / **Chromium** (`CHROME_PATH` if not in default install path)

## Quick Start (Fresh Clone)

### 1. Clone and install dependencies

```bash
git clone https://github.com/bapanapallijoshitha/brief-read.git
cd brief-read

# Backend virtual environment
python -m venv backend/.venv
# Windows PowerShell:
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
# macOS / Linux:
# backend/.venv/bin/python -m pip install -r backend/requirements.txt

# Frontend dependencies
npm ci --prefix frontend
```

### 2. Environment variables (`.env.example`)

BriefReady works out of the box in **Basic mode** with **no API keys**. To enable optional AI extraction (Groq primary, Gemini secondary):

```bash
# Copy backend/.env.example to backend/.env and add keys if desired (never commit .env)
cp backend/.env.example backend/.env
```

`backend/.env.example` variables (no secrets committed):

| Variable | Purpose | Default / Notes |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Primary AI provider key | Optional; omitted -> skips Groq |
| `GROQ_MODEL` | Groq model identifier | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Secondary AI fallback key | Optional; omitted -> skips Gemini |
| `GEMINI_MODEL` | Primary Gemini model | `gemini-3.6-flash` |
| `GEMINI_FALLBACK_MODEL` | Secondary Gemini model | `gemini-3.8-flash` |
| `LLM_ENABLED` | Global AI toggle | `true` (`false` forces Basic mode) |
| `TRUST_PROXY` | Use `X-Forwarded-For` for rate limits | `false` locally / `true` in `render.yaml` |
| `ALLOWED_ORIGINS` | CORS origin allowlist | `http://localhost:5173,http://127.0.0.1:5173` |

`frontend/.env.example`: optional `VITE_API_BASE_URL` (leave empty for same-origin Vite proxy or single-service deploy).

### 3. Run locally (backend + frontend)

**Option A — Single launcher (dev mode):**
```bash
backend/.venv/Scripts/python.exe dev.py
# Or on macOS/Linux: backend/.venv/bin/python dev.py
```

**Option B — Run backend and frontend separately:**
```bash
# Terminal 1: FastAPI backend (:8000)
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --port 8000 --reload

# Terminal 2: Vite frontend (:5173)
npm run dev --prefix frontend
```

**Option C — Single-service production preview (FastAPI serving built SPA):**
```bash
npm run build --prefix frontend
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --port 8000
```

## Basic Mode Without Keys

When `GROQ_API_KEY` and `GEMINI_API_KEY` are unset, `LLM_ENABLED=false`, *"Do not send to AI"* is checked, or both external AI providers fail/time out within the 20-second cross-provider budget, BriefReady runs in **Basic mode** using deterministic rules (`backend/app/rule_engine.py`, `backend/app/lexicon.py`) and displays the **"Basic mode: lower accuracy"** badge. Every feature—extraction, risk detection, clarification questions, scope change checks, approvals, JSON backup, Markdown export, and Print-to-PDF—works without any API keys.

## Running Tests & Build

```bash
# Backend pytest suite (79 tests, offline + mocked Groq/Gemini)
backend/.venv/Scripts/python.exe -m pytest backend/tests -v

# Frontend unit tests (14 tests covering storage, export/import, approvals, scope tracking, Markdown, samples)
node tests/frontend/run_unit_tests.mjs

# TypeScript check & production Vite bundle
npm run build --prefix frontend

# Single-service headless Chrome CDP verification suites (after frontend build)
backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage0.py
backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage1.py
backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage2.py
backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage3.py
backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage5.py
backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage6_reliability.py

# Deterministic 64-request benchmark (prints report to stdout; pass --output <path> to write a file)
backend/.venv/Scripts/python.exe scripts/benchmark.py
```

## Deploy on Render

BriefReady deploys as a single Docker Web Service configured in `render.yaml` and `Dockerfile`:
1. Stage 1 builds `frontend/dist` (`npm ci && npm run build`).
2. Stage 2 installs `backend/requirements.txt`, copies `backend/app` and `frontend/dist` into `/app/backend/static` (`FRONTEND_DIST_DIR=/app/backend/static`), and runs `uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers`.
3. Configure `GROQ_API_KEY`, `GEMINI_API_KEY`, and `ALLOWED_ORIGINS` as secret environment variables in Render (`sync: false`). Health check endpoint: `/health`.
4. **Timeouts & Limits:** Cross-provider AI budget is **20s** (`10s` Groq HTTP timeout, `12s` Gemini timeout with `10s` floor, `1` retry on `bad_json`) before falling back to Basic mode; frontend requests use a **65s** abort timeout, and the backend enforces an in-memory **60 requests/min** sliding-window IP rate limit (`15,000` / `10,000` character input caps).

> **Note:** Latest local implementation commits (`f86feda` plus release docs/CI polish) are **not yet pushed or deployed**; live Render (`https://briefready-jmpz.onrender.com/`) reflects `origin/main` (`d19a8d0`) until pushed.

## Multilingual Limits

- Extraction rules and vague-term lexicons are calibrated primarily for **English** requests.
- Mixed-language English + **Telugu** or **Hindi** (both romanised, e.g., `kavali`, `twaraga`, `vaddu`, `chahiye`, `jaldi`, `nahi`, `shayad`, and native Telugu/Devanagari script) keeps exact verbatim quotes, never silently translates client wording, emits a low-confidence language notice, and marks uncertain meanings as **Unclear** or **Assumption** instead of inventing confirmed requirements.
- Rich multi-clause non-English sentences without AI extraction may leave fields as **Missing** for manual review.

## Storage & Privacy Note

- **No server database:** BriefReady stores zero client requests or briefs on the server (`"storage": "none"` on `/health`).
- **Browser-only persistence:** Projects, baselines, replies, scope history, and approvals are stored only in browser `localStorage`. Export JSON backups regularly from the Dashboard.
- **PII & secret protection:** Email addresses and phone numbers are masked (`redact_pii_for_llm`) before any external AI call. Client text is never echoed in 422 validation errors or backend logs, and pasted HTML/script tags render strictly as plain text.

## Documentation Index

- [docs/FEATURES.md](docs/FEATURES.md) — Complete verified feature inventory
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture, provider chain, quote verification, scope diff, security
- [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) — Measured test matrix, benchmark metrics, 6-sample readiness comparison
- [docs/ROADMAP.md](docs/ROADMAP.md) — Product roadmap & deliberately dropped items
- [docs/DISCLOSURE_AND_SUBMISSION.md](docs/DISCLOSURE_AND_SUBMISSION.md) — Timeline honesty, Round 2->3 fixes, plan changes, demo script, limitations
- [docs/UX_TEST_SCRIPT.md](docs/UX_TEST_SCRIPT.md) — Usability test script & heuristic review
