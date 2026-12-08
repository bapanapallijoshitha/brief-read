# BriefReady

**Evidence-backed client-request analysis and project brief preparation for freelancers and small teams.**

- **Live Demo:** https://briefready-jmpz.onrender.com/
- **GitHub:** https://github.com/bapanapallijoshitha/brief-read

![BriefReady Workspace](docs/ux/after-1366-light.png)

## Overview & Key Features

BriefReady converts unstructured client messages and follow-up replies into structured, editable project briefs without inventing missing assumptions. Every **Confirmed** or **Unclear** claim must verify against a single client quote in code; unstated items stay **To be confirmed**.

- Side-by-side quote highlighting, contradiction detection (`needs_check`), self-corrections (`superseded_by`), spam/scam alerts, and multi-project workspaces (`localStorage`).
- Editable Draft Brief, 3-group Checklist, reply-to-update diffing (up to 3 replies), 7-factor Readiness Score (0–100), Markdown export, and Print-to-PDF.

## Three Major Innovations

1. **Smart Requirement Intelligence (`REQ-001`…):** Links requirements to deliverables, acceptance criteria (`To be confirmed` unless verified), vague/duplicate flags, and a 6-metric Traceability Dashboard.
2. **Intelligent Risk & Clarification Engine:** Flags missing budget, unclear deadlines, scope creep, technical gaps, dependencies, and conflicts into severity cards with targeted 5-category client questions.
3. **Scope Change Management & Client Approval:** Compares later requests against locked baselines (new, modified, removed, unchanged, unclear), flags expansion, tracks requirement/brief sign-off history, and prevents unapproved changes from entering scope.

## Tech Stack & Architecture

- **Frontend:** React 19, TypeScript, Vite 6, `lucide-react` | **Backend:** Python 3.12, FastAPI, Pydantic v2, Uvicorn, `google-genai`
- **Pipeline:** `Browser SPA (same-origin fetch)` → `FastAPI (normalizer → rule engine + optional Gemini AI → quote verifier → conflict & risk engines → scope & brief builders)`

```text
├── backend/app/          # FastAPI routes, rules, Gemini adapter, quote verifier, intelligence & scope engines
├── backend/tests/        # 44 pytest cases + requests_30 / unseen_10 / corrections / followup datasets
├── frontend/src/         # React + TypeScript SPA, ProjectDashboard & WorkspacePanels
├── docs/                 # Detailed architecture, benchmarks, disclosures & usability script
├── Dockerfile            # Multi-stage Node 22 + Python 3.12 single-service build
└── render.yaml           # Single Render Free Web Service Blueprint
```

## Run Locally

```powershell
# Quick launcher (starts FastAPI on :8000 and Vite on :5173)
backend\.venv\Scripts\python.exe dev.py
```

Manual setup: copy `backend/.env.example` to `backend/.env` (set `GEMINI_API_KEY` optionally; Basic rules-only mode works with no key), install `backend/requirements.txt` and `frontend/package-lock.json` (`npm ci`), then start Uvicorn (`uvicorn app.main:app --app-dir backend --port 8000`) and Vite (`npm run dev --prefix frontend`). Run tests with `pytest -c backend/pytest.ini backend/tests`.

## API Endpoints & Single-Service Deployment

- **Endpoints:** `GET /health`, `POST /api/analyze`, `POST /api/recompute`, `POST /api/v1/scope-check` (`/api/scope-check`), plus `/` and SPA fallback for client routes.
- **Render (Single Free Docker Web Service):** `Dockerfile` compiles `frontend/dist` with `VITE_API_BASE_URL=""` into `/app/backend/static` so FastAPI serves both SPA assets and `/api/*` on `0.0.0.0:$PORT`. In Render Dashboard → **Environment**, add your secret `GEMINI_API_KEY` (default models in `render.yaml`: `GEMINI_MODEL=gemini-3.6-flash`, `GEMINI_FALLBACK_MODEL=gemini-3.8-flash`).

## Team, Limitations & Future Improvements

- **Team HackAgnt (Solo):** Bapanapalli Lakshmi Narasimha Joshitha — Vignans Foundation for Science, Technology and Research.
- **Limitations:** Pattern lexicons target English (plus common Hinglish/Telugu cues); data persists per browser without multi-user cloud storage; Render Free tier spins down when idle (~20–60s wake).
- **Future Improvements:** Cloud database sync, shareable client approval links, DOCX export, and expanded language packs. Detailed reports live in [docs/](docs/).
