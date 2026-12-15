# BriefReady

**Turn unstructured client messages into evidence-backed project briefs. Surface risks, prioritise clarification questions, and control scope changes before and during delivery.**

BriefReady helps freelancers, developers, and small product teams understand what a client explicitly requested before quoting or writing code.

Paste a client message to extract structured requirements, verify every claim against exact client quotes, detect missing decisions or contradictions, and generate ready-to-send clarification questions. When a client sends a follow-up reply, BriefReady compares it against the baseline scope and lets you approve or reject each change individually.

- **Live Application:** https://briefready-jmpz.onrender.com/
- **GitHub Repository:** https://github.com/bapanapallijoshitha/brief-read

*Note: Hosted on Render Free Tier — the first request after inactivity may take `20–60s` while the container wakes.*

---

## 1. The Problem

Client inquiries arrive as messy emails or chat threads rather than structured specifications. A client may ask for *"a modern website quickly"* without specifying:
- Exact pages, screens, or functional deliverables.
- Target calendar deadline or realistic schedule.
- Numeric budget or currency.
- Content ownership, design references, and included revision rounds.

Later in the project, follow-up messages often add requests or alter constraints informally. Treating assumptions or vague messages as agreed scope leads to unpaid rework, missed deadlines, and scope creep disputes.

---

## 2. What BriefReady Does

BriefReady turns raw client messages and up to three follow-up replies into structured, reviewable project outputs while preserving exact traceability to client wording:

- **Confirmed:** Requirements backed by an explicit, code-verified verbatim quote from the client's message.
- **Unclear:** Vague, hedged, or negated wording (`"modern"`, `"ASAP"`, `"maybe a blog"`) flagged with the client's phrase so you can clarify before quoting.
- **Missing:** Expected brief fields (`Budget`, `Deadline`, `Revision rounds`, `Definition of done`, etc.) not yet stated by the client — kept as **To be confirmed** rather than guessed.
- **Assumption:** AI-extracted claims whose quote could not be verified (`quote not verified`) — withheld from the confirmed Brief and transcript highlights so invented requirements never pass as client instructions.

---

## 3. Core Round 3 Improvements

### Improvement 1: Smart Requirement Intelligence

Extracts structured requirements (project type, pages/scope, features, platform/stack, visual style, deadlines, budgets, content ownership, revisions, integrations, and definition of done) and validates every item in Python (`backend/app/quote_verifier.py`).

- **Code-Verified Evidence:** Ignores any model-supplied `verified` flag. Every `Confirmed` or `Unclear` item is matched in code against a single source message.
- **Strict Verification Rules:** Exact NFKC matches retain exact character spans for bidirectional highlighting in the transcript. Bounded fuzzy matching requires identical digits, currency markers, and date tokens and can never produce `Confirmed` (downgraded to `Unclear`).
- **No Unverified Quotes in Briefs:** Any unverified AI claim becomes **Assumption** (`"quote not verified"`) with its unverified quote removed from the Brief and DOM.
- **Honest Normalisation:** Currency is never guessed on bare numbers (`50k` stays currency-unspecified), unanchored relative dates (`"next Friday"`) display `"date not resolved"`, and stable requirement IDs (`REQ-001`…) persist across edits and replies.

### Improvement 2: Intelligent Risk and Clarification Engine

Inspects extracted requirements for omissions, ambiguity, and contradictions, then prioritises what to ask the client next.

- **Risk Detection:** Flags missing budgets, missing or vague deadlines, unspecified deliverables, vague visual/performance expectations, contradictions (`Statement A` vs `Statement B` shown side by side on desktop and stacked on mobile), and revision risks across a **4-state revision policy** (`explicit_cap`, `unlimited`, `ambiguous`, `not_mentioned`).
- **Accessible Priority Grouping:** Critical/High risks are expanded by default; Medium and Low risks start collapsed behind `aria-expanded` toggles with distinct non-critical styling for Low risks.
- **High-Priority-First Questions:** Clarification questions include one-line *"Why it matters"* notes and ready-to-send phrasing, ordered **High priority first** across the UI, **Copy all**, and Markdown export.
- **Project Readiness (`0–100`):** Weighted 9-field readiness score with per-field breakdown, readiness tier labels (`80–100`, `50–79`, `0–49`), recalculation after approved scope changes, and the disclaimer *"Decision-support indicator, not a guarantee that a project is safe to accept."*

### Improvement 3: Scope Change Management

Compares follow-up client replies against the locked baseline (or active working brief) via `/api/v1/scope-check` (and `/api/scope-check`).

- **Two Comparison Modes:**
  - **Adds to the original (`incremental`, default):** Evaluates new requests while keeping unmentioned baseline items `Unchanged` unless explicitly removed.
  - **Replaces the full scope (`replace`):** Treats the message as a complete replacement spec and flags baseline items omitted from the replacement as `Removed` (`needs your review`).
- **Five Change Classifications:**
  - **Added:** New page, deliverable, or feature not present in the baseline.
  - **Modified:** Updated existing constraint or deliverable (old value struck through, new value highlighted).
  - **Removed:** Explicit cancellation or replacement omission, retaining the original baseline value and removal evidence.
  - **Unchanged:** Reply statement that aligns with the agreed baseline.
  - **Unclear change:** Hedged, ambiguous, or contradictory change phrasing requiring clarification before acceptance.
- **Decision & Brief Control Workflow:**
  - **Actionable vs Unchanged items:** Only actionable changes (`Added`, `Modified`, `Removed`, `Unclear change`) start with a **Pending** status for review; **Unchanged** items are recorded in history as confirmations and do not require approval.
  - **Per-Item Decisions:** Review each actionable change individually as **Pending**, **Approved**, or **Rejected** (persisted in `localStorage` with timestamps), and use **Copy approval request** on pending items.
  - **Safe Brief & Readiness Updates:** Only **Approved** changes update the working Brief and recalculate **Project Readiness** (`Pending` and `Rejected` changes remain excluded from the working Brief and stay logged in **Complete Change History**).
  - **Evidence & Impact Notes:** Every item keeps its supporting client quote alongside deliverables, budget, and timeline impact notes explicitly labelled **`estimate`**.

---

## 4. Try BriefReady in 1 Minute

1. Open the app (`https://briefready-jmpz.onrender.com/` or `http://localhost:5173` locally).
2. Click one of the six built-in sample buttons, such as **Missing budget** or **Contradictory requirements**.
3. Review the extracted **Review** cards (`Confirmed`, `Unclear`, `Missing`, `Assumption`) and click a requirement to highlight its supporting quote in the original message.
4. Check the **Risk** tab (High risks open, Medium/Low collapsed) and **Questions** tab (High-priority questions first).
5. Open **Brief** and lock a baseline, then click **Scope-creep reply** (or switch to **Scope** and paste a follow-up reply in either comparison mode).
6. Mark one detected change **Approved** and another **Rejected**, then inspect **Brief** and **Complete Change History** to confirm only the approved change updated the working brief.
7. Reload the page to confirm `localStorage` persistence, or open **Dashboard** to export a JSON backup.

*No account, sign-up, or API key is required.*

---

## 5. Architecture & Technology Stack

BriefReady runs as a stateless, single-service web application serving a built React SPA and FastAPI API from one origin:

```text
Browser (React 19 + TypeScript + Vite 6)
  - App.tsx, WorkspacePanels.tsx, ProjectDashboard.tsx, storage.ts
  - Local persistence only (localStorage + JSON export/import; no server DB)
          |
          | Same-origin JSON (/health, /api/analyze, /api/recompute,
          |                   /api/v1/scope-check, /api/scope-check)
          v
FastAPI Backend (backend/app/main.py)
  - Security headers (CSP, X-Frame-Options, nosniff, Referrer-Policy) & 60/min IP rate limit
  - normalizer.py + preprocessor.py  (offsets, currency/date normalisation, language notice)
  - rule_engine.py + lexicon.py      (deterministic Basic mode rules)
  - llm_adapter.py                   (PII redaction, Groq -> Gemini -> Basic, 20s budget)
  - quote_verifier.py                (verbatim + strict fuzzy verification)
  - conflict_detector.py + intelligence.py + scope_checker.py
```

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 6, custom accessible UI primitives (`lucide-react`) |
| Backend | Python 3.12+, FastAPI, Pydantic v2, Uvicorn |
| AI Providers | Groq (`openai/gpt-oss-20b` via `httpx`) primary; Google Gemini (`gemini-3.6-flash` / `gemini-3.8-flash` via `google-genai`) secondary |
| Persistence | Browser `localStorage` + schema-versioned (`schema_version: 1`) JSON export/import |
| Hosting | Single Docker container on Render Free Tier |

---

## 6. AI Providers & Basic Mode Fallback

When server API keys are configured and **Do not send to AI** is unchecked:
1. **Groq** runs first (`10s` HTTP timeout).
2. On failure or after `1` retry for invalid JSON (`bad_json`), **Google Gemini** runs as secondary fallback (`12s` request timeout, `10s` server deadline floor), checking `GEMINI_FALLBACK_MODEL` only if budget remains.
3. All external AI attempts share a **20-second total budget** (`TOTAL_LLM_BUDGET_SECONDS`).

If neither provider is configured, AI fails or times out, `LLM_ENABLED=false`, or the user enables **Do not send to AI**, BriefReady switches automatically to **Basic mode**:
- Runs purely deterministic rules (`rule_engine.py`, `lexicon.py`) with zero external AI calls.
- Keeps all core intake, risk, clarification, scope comparison, approval, and export workflows functional.
- Clearly shows the **`Basic mode: lower accuracy`** badge (and a provider-fallback toast when falling back during a request).

---

## 7. Run Locally

### Prerequisites

- **Python** 3.12+ (tested locally on Python 3.14.6; Docker image uses `python:3.12-slim`)
- **Node.js** 20+ and **npm**
- Optional for browser CDP verification scripts: Google Chrome / Chromium (`CHROME_PATH`)

### Setup & Launch

1. **Clone the repository:**
   ```bash
   git clone https://github.com/bapanapallijoshitha/brief-read.git
   cd brief-read
   ```

2. **Create a Python virtual environment and install backend dependencies:**
   ```bash
   python -m venv backend/.venv
   ```
   **Windows (PowerShell):**
   ```powershell
   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```
   **macOS / Linux:**
   ```bash
   backend/.venv/bin/python -m pip install -r backend/requirements.txt
   ```

3. **Install frontend dependencies:**
   ```bash
   npm ci --prefix frontend
   ```

4. **Optional AI configuration (`backend/.env.example`):**
   Copy `backend/.env.example` to `backend/.env` if you want external AI enabled (never commit `.env`):

   | Variable | Purpose | Default / Example |
   |---|---|---|
   | `GROQ_API_KEY` | Primary AI provider key | Optional; omitted skips Groq |
   | `GROQ_MODEL` | Groq model identifier | `openai/gpt-oss-20b` |
   | `GEMINI_API_KEY` | Secondary AI fallback key | Optional; omitted skips Gemini |
   | `GEMINI_MODEL` | Primary Gemini model | `gemini-3.6-flash` |
   | `GEMINI_FALLBACK_MODEL` | Secondary Gemini model | `gemini-3.8-flash` |
   | `LLM_ENABLED` | Enable/disable AI calls | `true` (`false` forces Basic mode) |
   | `TRUST_PROXY` | Read client IP from `X-Forwarded-For` | `false` locally / `true` in `render.yaml` |
   | `ALLOWED_ORIGINS` | Allowed CORS origins | `http://localhost:5173,http://127.0.0.1:5173` |

   Without API keys, the app runs out of the box in **Basic mode**.

5. **Start both servers (`backend :8000` + `frontend :5173`):**
   **Windows (PowerShell):**
   ```powershell
   backend\.venv\Scripts\python.exe dev.py
   ```
   **macOS / Linux:**
   ```bash
   backend/.venv/bin/python dev.py
   ```
   Open `http://localhost:5173`.

---

## 8. Testing & Verification

All metrics below match the committed verification report in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) (revision `f86feda`):

| Verification Suite | Outcome | Command |
|---|---|---|
| Backend automated test suite (Pytest, offline + mocked Groq/Gemini + multilingual) | **79 / 79 passed** | `backend/.venv/Scripts/python.exe -m pytest backend/tests -v` |
| Frontend unit test suite (storage, import/export, approvals, scope diff, Markdown) | **14 / 14 passed** | `node tests/frontend/run_unit_tests.mjs` |
| TypeScript check & Vite production bundle (`tsc -b && vite build`) | **PASS** | `npm run build --prefix frontend` |
| Headless Chrome CDP browser automation (`stage0`, `stage1`, `stage2`, `stage3`, `stage5`, `stage6_reliability`) | **6 / 6 scripts passed** (Stage 6 includes **12 / 12** reliability checks) | `backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage*.py` |
| Deterministic 64-request accuracy benchmark (Basic mode) | **185/187 (98.9%)** on `requests_30.json`, **118/120 (98.3%)** combined vague/missing recall, **0** untraceable items | `backend/.venv/Scripts/python.exe scripts/benchmark.py` (writes to stdout; pass `--output <path>` to save a file) |

*Note on GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)): CI runs `pytest`, `node tests/frontend/run_unit_tests.mjs`, `npm run build --prefix frontend`, and Playwright smoke (`scripts/pw_smoke.mjs`) on push and pull requests.*

### Key Verified Scope-Management & End-to-End Workflows
- Baseline brief locking, incremental (`Adds to the original`) vs full-replacement (`Replaces the full scope`) reply comparisons.
- Multi-page `Added` / `Removed` / `Modified` / `Unchanged` / `Unclear change` classification without mistaking generic phrases like `"the website"` for a project-type change.
- Individual `Pending`, `Approved`, and `Rejected` decisions persisted in `localStorage` across page reloads.
- Approved changes updating the working brief and recalculating Project Readiness while `Pending` and `Rejected` changes remain excluded in history.
- Schema-v1 JSON backup export/import (secret key stripping, `5 MB` validation cap, duplicate `Keep both`/`Skip`), `QuotaExceededError` degradation banner, Markdown export, Print-to-PDF (`@media print`), and XSS plain-text rendering.

---

## 9. Deployment on Render

BriefReady deploys as a single Docker Web Service via [Dockerfile](Dockerfile) and [render.yaml](render.yaml):

1. Stage 1 (`node:22-slim`) installs frontend packages (`npm ci`) and builds `frontend/dist` (`VITE_API_BASE_URL=""` for same-origin requests).
2. Stage 2 (`python:3.12-slim`) installs `backend/requirements.txt`, copies `backend/app` and `frontend/dist` into `/app/backend/static` (`FRONTEND_DIST_DIR=/app/backend/static`), and starts:
   `uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers`.
3. In Render, connect `https://github.com/bapanapallijoshitha/brief-read`, configure `GROQ_API_KEY`, `GEMINI_API_KEY`, and `ALLOWED_ORIGINS` as secret environment variables (`sync: false`), and use `/health` as the health check path.
4. Enforced limits: `15,000` / `10,000` character input limits, `65s` frontend request timeout, `20s` cross-provider AI budget, and an in-memory `60 requests/min` IP sliding-window rate limit.

---

## 10. Privacy & Known Limitations

- **Browser-local storage:** Projects, baselines, replies, approvals, and history are saved only in browser `localStorage` with no server database (`"storage": "none"` on `/health`).
- **No cross-device sync:** Data does not sync between devices or browsers; clearing browser site data removes local projects unless you export a JSON backup.
- **No encryption/account claims:** Because projects live only in browser `localStorage`, server-side encryption at rest, user accounts, and cross-device cloud backup do not exist.
- **PII redaction before AI calls:** Email addresses and phone numbers are masked (`redact_pii_for_llm`) before sending text to Groq or Gemini; client text is omitted from `422`/`500` errors and backend logs, and **Do not send to AI** keeps analysis completely offline/server-local in Basic mode.
- **Estimates are approximate:** Deliverable, timeline, and budget impact notes on scope changes are heuristic guidance explicitly marked **`estimate`**.
- **Language scope:** Rules are calibrated for English; mixed English + Telugu/Hindi (romanised and native script) is tested via dedicated sample fixtures that keep exact quotes, avoid silent translation, and mark uncertain meanings `Unclear`/`Assumption` — full multilingual fluency is not claimed.
- **Unresolved dates & currencies:** Unanchored relative dates (`"next Friday"`) show `"date not resolved"`; bare amounts (`"50k"`) leave currency unspecified rather than assuming a currency.
- **Free hosting cold starts:** On Render Free Tier, idle containers sleep and may take `20–60s` to respond to the first request.
- **Pending human usability sessions:** Automated accessibility and CDP checks pass; live moderated sessions with 3–5 human testers ([docs/UX_TEST_SCRIPT.md](docs/UX_TEST_SCRIPT.md)) have not yet been conducted.

---

## 11. Project Documentation

- [docs/FEATURES.md](docs/FEATURES.md) — Verified feature inventory grouped by core workflow and Round 3 improvements
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Frontend/backend architecture, fallback chain, quote verifier, storage, and security
- [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) — Full Round 3 test matrix, 6-sample Readiness comparison, and deterministic benchmark
- [docs/ROADMAP.md](docs/ROADMAP.md) — Realistic future phases and deliberately deferred items
- [docs/DISCLOSURE_AND_SUBMISSION.md](docs/DISCLOSURE_AND_SUBMISSION.md) — Timeline honesty, Round 2-to-3 fixes, demo script, and testing checklist
- [docs/PRESENTATION.md](docs/PRESENTATION.md) — Concise presentation & architecture overview
- [docs/UX_TEST_SCRIPT.md](docs/UX_TEST_SCRIPT.md) — Moderated usability test protocol

---

## 12. Project Goal

BriefReady exists to make client scoping transparent and verifiable for freelancers and small teams: turn raw client messages into quote-backed briefs, ask high-impact questions early, and ensure every post-baseline scope change requires explicit user approval before entering the working brief.

**Analyse requirements. Clarify expectations. Control scope.**
