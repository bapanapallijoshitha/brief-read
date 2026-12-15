# BriefReady

**Turn messy client messages into verified project briefs. Identify risks, clarify requirements, and control scope changes.**

BriefReady helps freelancers, developers, agencies and project teams understand exactly what a client is asking for before starting work.

Paste a client's message and BriefReady extracts requirements, checks evidence, identifies missing information and generates clarification questions. When the client changes their mind, it compares the new reply with the original brief and lets you decide which changes to accept.

- **Live App:** https://briefready-jmpz.onrender.com/
- **GitHub:** https://github.com/bapanapallijoshitha/brief-read

*Free hosting: the first request after inactivity may take up to a minute.*

---

## The Problem

Client requests are often incomplete, unclear or constantly changing.

A client might ask for a website without specifying:
- Exactly which pages are required.
- The project deadline.
- The budget.
- Required features and deliverables.
- Revision limits.

Later, the client may introduce new requirements without clearly explaining how they affect the original agreement.

This can lead to misunderstandings, unexpected work and scope creep.

## What BriefReady Does

BriefReady turns unstructured client messages into structured, evidence-backed project information.

It identifies:

- **Confirmed:** Requirements supported by the client's exact words.
- **Unclear:** Information that needs clarification.
- **Missing:** Important details the client has not provided.
- **Assumption:** Details whose quote could not be verified (`quote not verified`) and must not be treated as confirmed requirements.

Every confirmed requirement includes supporting text from the original message. Users can inspect the evidence and see the corresponding quote highlighted.

BriefReady does not treat assumptions as confirmed client instructions.

---

## Core Features — Three Round 3 Improvements

### 1. Smart Requirement Intelligence

Extracts project requirements from unstructured client messages and checks each requirement against the original text in Python code (`backend/app/quote_verifier.py`), ignoring model-supplied `verified` flags.

- Identifies `Confirmed`, `Unclear`, `Missing` and `Assumption` information.
- Provides supporting client quotes for extracted requirements (fuzzy fallback never marks `Confirmed`).
- Highlights the original text when a requirement is selected (`quote not verified` items withheld from Brief and DOM).
- Helps users distinguish actual client instructions from assumptions.

### 2. Intelligent Risk and Clarification Engine

Identifies potential project risks and generates prioritised questions to resolve missing or unclear information.

- Detects vague requirements and side-by-side conflicting instructions (`Statement A` vs `Statement B`).
- Identifies missing deadlines, budgets, deliverables and 4-state revision limits (`explicit_cap`, `unlimited`, `ambiguous`, `not_mentioned`).
- Highlights High/Critical risks upfront while collapsing Medium/Low risks behind accessible toggles (`aria-expanded`).
- Generates High-priority-first questions (`Copy all` & Markdown) and computes **Project Readiness** (`0–100`) with a decision-support disclaimer.

### 3. Scope Change Management

Compares a client's follow-up reply against the original project brief to identify and manage scope changes.

**Two comparison modes:**
- **Adds to the original:** Identifies changes introduced by a new reply while retaining the original scope (default).
- **Replaces the full scope:** Compares the new reply as a replacement for the previous scope (flagging omissions as `Removed` needing review).

**Five change classifications:**
- **Added:** A new requirement introduced by the client.
- **Modified:** An existing requirement has changed (old value struck through, new value highlighted).
- **Removed:** An existing requirement has been removed.
- **Unchanged:** An existing requirement remains the same.
- **Unclear change:** The client's wording is ambiguous or does not clearly establish a change.

**Individual change decisions:**

Each actionable change (`Added`, `Modified`, `Removed`, or `Unclear change`) starts with a **Pending** status.

Users can individually set each item to:
- **Approved:** Accept the proposed change into the working project brief.
- **Rejected:** Exclude the proposed change from the working brief.
- **Pending:** Keep the change awaiting a decision (with **Copy approval request** available).

Only **Approved** changes are applied to the working project brief, and Project Readiness is recalculated after approved changes.

Pending and Rejected changes do not alter the working brief. Decisions and change records are retained in **Complete Change History** with timestamps. Unchanged items are recorded in the history without requiring approval.

Supporting client quotes and impact notes labelled **`estimate`** help users review changes before making decisions. This ensures that AI-detected changes do not automatically become accepted project requirements.

---

## Try BriefReady in 1 Minute

1. Open the application.
2. Select a sample client message, such as **Missing budget**.
3. Analyse the message and review the extracted requirements.
4. Examine Confirmed, Unclear, Missing and Assumption items.
5. Select a requirement to inspect its supporting client quote.
6. Review identified risks and suggested clarification questions.
7. Try **Scope-creep reply** (loads a full scope-change example) or lock your brief in **Brief** and add a follow-up reply under **Scope**.
8. Review detected changes and individually mark them **Approved** or **Rejected**.
9. Check the updated brief and **Complete Change History**.

**No sign-up or API key is required to try the application.**

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 6 |
| Backend | Python 3.12+, FastAPI, Pydantic v2 |
| AI providers | Groq (`openai/gpt-oss-20b` primary) and Google Gemini (`gemini-3.6-flash` / `gemini-3.8-flash` secondary) |
| AI communication | `httpx` (Groq REST API) & `google-genai` SDK (Gemini) |
| Testing | Pytest (`79/79`), Node frontend unit runner (`14/14`), Headless Chrome CDP (`6/6`) |
| Deployment | Docker, Render Free Tier (single-service SPA + API) |
| Storage | Browser `localStorage` + Schema-v1 JSON export/import |

### AI Provider and Fallback System

BriefReady supports Groq (primary) and Gemini (secondary fallback) for AI-powered analysis, bounded by a **20-second total cross-provider budget** (`10s` Groq HTTP timeout, `12s` Gemini timeout with `10s` floor, and `1` retry on invalid JSON).

When AI providers are unavailable, disabled or fail within the configured fallback time, BriefReady automatically switches to its built-in **Basic mode**:
- Uses deterministic rules (`backend/app/rule_engine.py`, `backend/app/lexicon.py`) instead of AI.
- Keeps the main application features available without any API keys.
- Displays the badge: **`Basic mode: lower accuracy`**.
- Produces simpler results than AI-powered analysis.

Users can also check **Do not send to AI** to run strictly in Basic mode.

---

## Run Locally

### Requirements

- Python 3.12+ (tested locally on Python 3.14.6; Docker image uses `python:3.12-slim`)
- Node.js 20+ and npm
- Optional for browser CDP tests: Google Chrome / Chromium (`CHROME_PATH`)

### Installation

Clone the repository:

```bash
git clone https://github.com/bapanapallijoshitha/brief-read.git
cd brief-read
```

Create a Python virtual environment:

```bash
python -m venv backend/.venv
```

Install backend dependencies:

**Windows:**

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

**macOS / Linux:**

```bash
backend/.venv/bin/python -m pip install -r backend/requirements.txt
```

Install frontend dependencies:

```bash
npm ci --prefix frontend
```

Start the application:

**Windows:**

```powershell
backend\.venv\Scripts\python.exe dev.py
```

**macOS / Linux:**

```bash
backend/.venv/bin/python dev.py
```

Open: `http://localhost:5173`

### Optional AI Configuration (`backend/.env.example`)

Copy `backend/.env.example` to `backend/.env` and add your keys if desired (never commit `.env`):

| Variable | Purpose | Default / Notes |
|---|---|---|
| `GROQ_API_KEY` | Primary AI provider key | Optional; omitted -> skips Groq |
| `GROQ_MODEL` | Groq model identifier | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Secondary AI fallback key | Optional; omitted -> skips Gemini |
| `GEMINI_MODEL` | Primary Gemini model | `gemini-3.6-flash` |
| `GEMINI_FALLBACK_MODEL` | Secondary Gemini model | `gemini-3.8-flash` |
| `LLM_ENABLED` | Global AI toggle | `true` (`false` forces Basic mode) |
| `TRUST_PROXY` | Use `X-Forwarded-For` for rate limits | `false` locally / `true` in `render.yaml` |
| `ALLOWED_ORIGINS` | CORS origin allowlist | `http://localhost:5173,http://127.0.0.1:5173` |

Without API keys, the application runs cleanly in Basic mode.

---

## Testing and Verification

BriefReady includes backend, frontend and browser-level verification.

| Test category | Verified result | Command |
|---|---:|---|
| Backend tests (Pytest) | **79 / 79** | `backend/.venv/Scripts/python.exe -m pytest backend/tests -v` |
| Frontend unit tests | **14 / 14** | `node tests/frontend/run_unit_tests.mjs` |
| TypeScript check & Vite build | **PASS** | `npm run build --prefix frontend` |
| Headless Chrome CDP verification scripts | **6 / 6** (`12 / 12` reliability checks) | `tests/browser/cdp_verify_stage{0,1,2,3,5,6_reliability}.py` |
| Deterministic 64-request benchmark | **185/187 (98.9%)** accuracy, **118/120 (98.3%)** recall, **0** untraceable | `backend/.venv/Scripts/python.exe scripts/benchmark.py` (prints to stdout; optional `--output <path>`) |

### Verified Workflows

- Requirement extraction and evidence traceability (`QuoteVerifier`).
- Incremental (`Adds to the original`) and full-replacement (`Replaces the full scope`) comparisons.
- `Added`, `Modified`, `Removed`, `Unchanged` and `Unclear change` classifications.
- Individual `Pending` / `Approved` / `Rejected` decisions persisted in `localStorage`.
- Approved changes updating the working brief and recalculating Project Readiness.
- Schema-v1 JSON export/import, Markdown export, Print-to-PDF (`@media print`), and Complete Change History.

Detailed results: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

---

## Deployment on Render

The repository deploys as a single Docker Web Service configured in `Dockerfile` and `render.yaml`:
1. Stage 1 builds `frontend/dist` (`npm ci && npm run build`).
2. Stage 2 installs `backend/requirements.txt`, copies `backend/app` and `frontend/dist` into `/app/backend/static` (`FRONTEND_DIST_DIR=/app/backend/static`), and runs `uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers`.
3. Configure `GROQ_API_KEY`, `GEMINI_API_KEY`, and `ALLOWED_ORIGINS` as secret environment variables in Render (`sync: false`). Health check endpoint: `/health`.
4. **Limits & Timeouts:** Frontend fetch aborts after `65s`; backend enforces `15,000` / `10,000` character input caps and an in-memory `60 requests/min` sliding-window IP rate limit.

---

## Privacy and Limitations

### Data Storage
- Projects, baselines, replies and scope history are saved in the browser using `localStorage`.
- Data is not synchronised between devices.
- Clearing browser data can remove saved projects.
- Use **Export all projects (JSON)** on the Dashboard (or **Export JSON backup** in **Privacy & Data**) to keep a backup.

### Privacy
- Project information is not stored in persistent server storage (`"storage": "none"` on `/health`).
- Email addresses and phone numbers are masked (`redact_pii_for_llm`) before AI requests; client text is never echoed in `422`/`500` errors or logs.
- Users can enable **Do not send to AI** to stay strictly in Basic mode.

### Accuracy
- AI-generated results should be reviewed before accepting requirements or changes.
- Basic mode has lower accuracy than AI-powered analysis.
- Estimated effort, timeline and budget impact notes are approximate and labelled `estimate`.

### Language Support
- BriefReady is primarily calibrated for English.
- Mixed English and Telugu/Hindi (romanised & native script) is tested using sample messages, preserves exact verbatim quotes without silent translation, emits a low-confidence notice, and marks uncertain meanings as **Unclear** or **Assumption**.
- Wider multilingual accuracy is not claimed.

### Dates and Currency
- Unanchored relative dates such as `"next Friday"` show `"date not resolved"` rather than guessing a calendar date.
- Bare figures such as `"50k"` leave currency unspecified rather than assuming a currency.

### Hosting
- The live application runs on Render's free tier; the first request after inactivity may take `20–60s` while the service wakes.

---

## Project Documentation

- [docs/FEATURES.md](docs/FEATURES.md) — Complete verified feature inventory
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System architecture, provider chain, quote verification, scope diff, security
- [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) — Measured test matrix, benchmark metrics, 6-sample readiness comparison
- [docs/ROADMAP.md](docs/ROADMAP.md) — Product roadmap & deliberately deferred items
- [docs/DISCLOSURE_AND_SUBMISSION.md](docs/DISCLOSURE_AND_SUBMISSION.md) — Timeline honesty, Round 2->3 fixes, plan changes, 2–3 min demo script, limitations
- [docs/PRESENTATION.md](docs/PRESENTATION.md) — Presentation & architecture summary
- [docs/UX_TEST_SCRIPT.md](docs/UX_TEST_SCRIPT.md) — Moderated usability test script

---

## Project Goal

BriefReady aims to make client-project communication clearer and more reliable.

It helps users understand what clients actually requested, identify what still needs clarification, and maintain control over changes throughout a project's lifecycle.

**Analyse requirements. Clarify expectations. Control scope.**
