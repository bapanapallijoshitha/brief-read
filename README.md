# BriefReady

**Evidence-backed client-request analyzer and honest project brief builder for freelancers and small teams.**

- **Live Deployment:** https://briefready-jmpz.onrender.com/
- **GitHub Repository:** https://github.com/bapanapallijoshitha/brief-read

## Overview

BriefReady transforms unstructured client messages and follow-up replies into quote-verified briefs, prioritized clarification questions, risk assessments, checklists, and scope-change impact reports without guessing missing details.

## Problem & Solution

- **Problem:** Messy client inquiries hide vague terms (*"modern"*, *"cheap"*), missing deadlines/budgets, contradictions, and unbounded scope (*"unlimited revisions"*). Generic AI assistants silently hallucinate assumptions, leading teams to under-quote and absorb unpaid rework.
- **Solution:** Every **Confirmed** or **Unclear** item is verified in code against an exact single-message client quote span (`quote_verifier.py`); unstated items remain strictly **To be confirmed**, while AI extraction adds nuance under deterministic guardrails.

## Key Features

- **Traceable Evidence & Quote Highlighting:** Clickable side-by-side quote spans, self-correction tracking (`superseded_by`), contradiction alerts (`needs_check`), and payment/phishing scam detection.
- **Requirement Intelligence (`REQ-001`…):** Deliverable mapping, verification states, duplicate/vague warnings, and a 6-metric Traceability Dashboard.
- **Risk & Clarification Engine:** Severity cards (`Critical`–`Low`) and 5-category client questions (`Formal email`, `Short chat`, `Numbered list`) + 7-factor Readiness Score (`0–100`).
- **Draft Brief, Checklist & Approvals:** Editable brief fields (`edited by you` recompute), 3-group checklist, client approval lock, reply diffing (up to 3 replies), and `POST /api/v1/scope-check` guard.
- **Multi-Project Workspaces:** Browser `localStorage` isolation, Light/Dark/Auto themes, Markdown export, and Print-to-PDF.

## Tech Stack & Architecture

- **Frontend:** React 19, TypeScript, Vite 6, `lucide-react` | **Backend:** Python 3.12, FastAPI, Pydantic v2, Uvicorn, `httpx`, `google-genai`
- **Hosting:** Single Docker Web Service on Render Free Tier serving built SPA assets and `/api/*` on `0.0.0.0:$PORT`.

```text
Browser SPA ──(same-origin fetch)──▶ FastAPI (/app/backend)
                                        ├── Normalizer & Preprocessor (PII masking for AI)
                                        ├── Deterministic Rule Engine (1–20 ms offline baseline)
                                        ├── AI Chain: Groq ─▶ Gemini ─▶ Basic Fallback
                                        ├── Quote Verifier (0 unverified claims allowed)
                                        └── Conflict, Intelligence, Risk & Scope Builders
```

## AI Provider Workflow

1. **Primary — Groq (`openai/gpt-oss-20b`):** Fast structured JSON Schema extraction via Groq Chat Completions (`reasoning_effort: "low"`, automatic `json_object` fallback on schema 400s, `12.0s` timeout).
2. **Secondary — Google Gemini (`gemini-3.6-flash` + `gemini-3.8-flash` fallback):** Triggered on eligible Groq failures with `models.get` accessibility verification, controlled exponential backoff, and a `>= 10s` `generate_content` deadline floor.
3. **Final Fallback — Basic Mode:** Deterministic rule engine runs automatically when keys are omitted or both providers fail (`provider: "basic"`, `fallback_used: true`), never blocking the user or misreporting failures as AI success.

## Installation & Environment Variables

```powershell
# Start FastAPI (:8000) and Vite (:5173) together locally
backend\.venv\Scripts\python.exe dev.py
```

Manual setup: copy `backend/.env.example` to `backend/.env`, install `backend/requirements.txt` and `frontend/package-lock.json` (`npm ci`), build frontend (`npm run build --prefix frontend`), and run `uvicorn app.main:app --app-dir backend --port 8000`.

| Variable | Purpose | Default / Notes |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Secret key for primary Groq extraction | Optional; omitted -> skips Groq |
| `GROQ_MODEL` | Groq model identifier | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Secret key for secondary Gemini fallback | Optional; omitted -> skips Gemini |
| `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` | Gemini primary/fallback models | `gemini-3.6-flash` / `gemini-3.8-flash` |
| `LLM_ENABLED` | Toggle AI extraction globally | `true` (`false` forces Basic mode) |
| `TRUST_PROXY` / `ALLOWED_ORIGINS` | Proxy IP rate-limit & CORS origins | `false` locally / `true` in `render.yaml` |

## API Endpoints & Testing

- **Endpoints:** `GET /health`, `POST /api/analyze`, `POST /api/recompute`, `POST /api/v1/scope-check` (`/api/scope-check`), `GET /robots.txt`, and single SPA catch-all route.
- **Tests:** `pytest -c backend/pytest.ini backend/tests` (**48 passed** offline with mocked AI), `npm run build --prefix frontend` (`tsc -b && vite build`), `python scripts/benchmark.py` (**0** untraceable items, **98.3%** vague/missing recall across `64` requests), and `node scripts/pw_smoke.mjs`.

## Screenshots

| Desktop Light (`1366px`) | Mobile Light (`375px`) |
| :---: | :---: |
| ![Desktop Workspace](docs/ux/after-1366-light.png) | ![Mobile Workspace](docs/ux/after-375-light.png) |

## Team, Limitations & Future Improvements

- **Team HackAgnt (Solo):** Bapanapalli Lakshmi Narasimha Joshitha — Vignans Foundation for Science, Technology and Research.
- **Limitations:** Rule lexicons target English (plus common Hinglish/Telugu cues); drafts persist per browser (`localStorage`) without multi-user cloud storage; Render Free tier spins down on idle (~20–60s wake).
- **Future Scope:** Cloud workspace sync, shareable client clarification links, `.docx` export, and expanded language packs. Further documentation lives in [docs/](docs/).
