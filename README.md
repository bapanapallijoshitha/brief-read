# BriefReady

**Turn unstructured client messages into evidence-backed project briefs. Surface risks, prioritise clarification questions, and control scope changes before and during delivery.**

BriefReady helps freelancers, developers, and small teams verify what a client explicitly asked for—before quoting, coding, or absorbing mid-project scope creep.

- **Live Application:** https://briefready-jmpz.onrender.com/ *(Render Free Tier: first request after inactivity may take `20–60s` to wake)*
- **GitHub Repository:** https://github.com/bapanapallijoshitha/brief-read

---

## Why BriefReady

Client requests often arrive as messy emails or chat messages that leave out pages, deadlines, budgets, asset ownership, or revision limits—then introduce informal changes later. Treating guesses or unverified AI summaries as agreed scope causes unpaid rework and timeline disputes.

BriefReady inspects client messages and up to three follow-up replies, separates fact from guesswork, highlights risks, and keeps every post-baseline change behind explicit user approval.

---

## Three Round 3 Improvements

### 1. Smart Requirement Intelligence

Extracts deliverables, pages, features, stack, visual references, deadlines, budgets, content ownership, revisions, integrations, and definition of done, then verifies every claim in Python (`backend/app/quote_verifier.py`):

- **Four Evidence Statuses:**
  - **Confirmed:** Backed by an exact, code-verified verbatim quote in the client's text.
  - **Unclear:** Vague, hedged, or negated wording (`"modern"`, `"ASAP"`, `"maybe a blog"`) needing clarification.
  - **Missing:** Expected fields not stated by the client — shown as **To be confirmed**, never guessed.
  - **Assumption:** AI-extracted claims whose quote could not be verified (`quote not verified`) — withheld from the confirmed Brief and DOM highlights.
- **Strict Verification:** Model-supplied `verified` flags are ignored. Bounded fuzzy fallback requires identical digits, currency tokens, and date units and can never mark an item `Confirmed` (downgraded to `Unclear`).
- **Honest Normalisation:** Bare numbers (`50k`) leave currency unspecified, unanchored relative dates (`"next Friday"`) display `"date not resolved"`, and stable requirement IDs (`REQ-001`…) persist across edits and replies.

### 2. Intelligent Risk and Clarification Engine

- **Risk & Conflict Detection:** Surfaces missing budgets/deadlines/deliverables, vague quality wording, side-by-side conflicts (`Statement A` vs `Statement B` stacking on mobile), and a **4-state revision policy** (`explicit_cap`, `unlimited`, `ambiguous`, `not_mentioned`).
- **Priority Triage:** Critical and High risks stay expanded; Medium and Low risks start collapsed behind accessible `aria-expanded` toggles with distinct non-critical styling for Low risks.
- **High-First Questions & Readiness:** Generates one-line *"Why it matters"* notes and ready-to-send questions sorted High priority first across screen, **Copy all**, and Markdown export, alongside a **Project Readiness** (`0–100`) score with tier labels (`80–100`, `50–79`, `0–49`) and the disclaimer *"Decision-support indicator, not a guarantee that a project is safe to accept."*

### 3. Scope Change Management

Compares follow-up replies against the locked baseline (or active brief) via `/api/v1/scope-check` and `/api/scope-check`:

- **Two Comparison Modes:**
  - **Adds to the original (`incremental`, default):** Evaluates new asks while keeping unmentioned baseline items `Unchanged` unless explicitly removed.
  - **Replaces the full scope (`replace`):** Treats the message as a full replacement and flags omitted baseline items as `Removed` (`needs your review`).
- **Five Change Classifications:** **Added**, **Modified** (old struck through, new highlighted), **Removed** (with original baseline evidence), **Unchanged**, and **Unclear change**.
- **Actionable Approval Workflow:** Only actionable changes (`Added`, `Modified`, `Removed`, `Unclear change`) start with **Pending** status and support individual **Pending**, **Approved**, and **Rejected** decisions (plus **Copy approval request**). **Unchanged** confirmations are logged in history without requiring approval.
- **Controlled Brief Updates:** Only **Approved** changes update the working Brief and recalculate Readiness; **Pending** and **Rejected** items stay excluded in **Complete Change History** alongside timestamps, quotes, and impact notes labelled **`estimate`**.

---

## Try BriefReady in 1 Minute

1. Open the app (`https://briefready-jmpz.onrender.com/` or `http://localhost:5173`).
2. Click a sample button such as **Missing budget** or **Contradictory requirements**.
3. Inspect **Review** cards (`Confirmed`, `Unclear`, `Missing`, `Assumption`) and click any item to highlight its verified quote.
4. Check **Risk** (High expanded, Medium/Low collapsed) and copy High-priority questions from **Questions**.
5. Lock a baseline in **Brief**, then click **Scope-creep reply** (or paste a reply in **Scope**).
6. Mark one change **Approved** and another **Rejected**, then check **Brief**, **Complete Change History**, or reload to confirm `localStorage` persistence.

*No account, sign-up, or API key is required.*

---

## Architecture & AI Fallback

```text
Browser (React 19 + TypeScript + Vite 6)
  - App.tsx, WorkspacePanels.tsx, ProjectDashboard.tsx, storage.ts
  - Local persistence only (localStorage + Schema-v1 JSON export/import; no server DB)
          |  Same-origin JSON (/health, /api/analyze, /api/recompute, /api/v1/scope-check)
          v
FastAPI Backend (backend/app/main.py)
  - Security headers (CSP, X-Frame-Options, nosniff, Referrer-Policy) & 60/min IP rate limit
  - normalizer.py + preprocessor.py + rule_engine.py + lexicon.py  (Basic mode rules)
  - llm_adapter.py (PII masking, Groq -> Gemini -> Basic, 20s budget, 1 bad-JSON retry)
  - quote_verifier.py + conflict_detector.py + intelligence.py + scope_checker.py
```

| Layer | Stack |
|---|---|
| Frontend | React 19, TypeScript, Vite 6, custom accessible UI components (`lucide-react`) |
| Backend | Python 3.12+, FastAPI, Pydantic v2, Uvicorn |
| AI Chain | **Groq** (`openai/gpt-oss-20b` via `httpx`, `10s` timeout) -> **Google Gemini** (`gemini-3.6-flash` / `gemini-3.8-flash` via `google-genai`, `12s` / `10s` floor) -> **Basic mode** within a **20s total budget** |
| Fallback Mode | Without keys, after provider failures/timeouts, when `LLM_ENABLED=false`, or when **Do not send to AI** is checked, deterministic rules run locally and display **`Basic mode: lower accuracy`** |
| Persistence | Browser `localStorage` + Schema-v1 JSON export/import (`5 MB` validation cap), Markdown, and Print-to-PDF (`@media print`) |

---

## Run Locally

**Prerequisites:** Python 3.12+ (tested locally on 3.14.6), Node.js 20+ and npm, plus Google Chrome/Chromium (`CHROME_PATH`) only if running browser CDP scripts.

1. **Clone and create a virtual environment:**
   ```bash
   git clone https://github.com/bapanapallijoshitha/brief-read.git
   cd brief-read
   python -m venv backend/.venv
   ```

2. **Install dependencies:**
   - **Windows (PowerShell):**
     ```powershell
     backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
     ```
   - **macOS / Linux:**
     ```bash
     backend/.venv/bin/python -m pip install -r backend/requirements.txt
     ```
   - **Frontend (all platforms):**
     ```bash
     npm ci --prefix frontend
     ```

3. **Optional AI configuration (`backend/.env.example`):**
   Copy `backend/.env.example` to `backend/.env` if enabling external AI (never commit `.env`; omitted keys default cleanly to Basic mode):

   | Variable | Purpose | Default / Example |
   |---|---|---|
   | `GROQ_API_KEY` | Primary AI key | Optional; omitted skips Groq |
   | `GROQ_MODEL` | Groq model ID | `openai/gpt-oss-20b` |
   | `GEMINI_API_KEY` | Secondary fallback key | Optional; omitted skips Gemini |
   | `GEMINI_MODEL` | Primary Gemini model | `gemini-3.6-flash` |
   | `GEMINI_FALLBACK_MODEL` | Secondary Gemini model | `gemini-3.8-flash` |
   | `LLM_ENABLED` | Global AI toggle | `true` (`false` forces Basic mode) |
   | `TRUST_PROXY` | Use `X-Forwarded-For` | `false` locally / `true` in `render.yaml` |
   | `ALLOWED_ORIGINS` | CORS origin allowlist | `http://localhost:5173,http://127.0.0.1:5173` |

4. **Run the dev servers (`http://localhost:5173` & `:8000`):**
   - **Windows:** `backend\.venv\Scripts\python.exe dev.py`
   - **macOS / Linux:** `backend/.venv/bin/python dev.py`

---

## Testing & Verification

Metrics below match the committed verification report in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) (implementation revision `f86feda`):

| Suite | Verified Outcome | Command |
|---|---|---|
| Backend automated suite (Pytest, offline + mocked AI + multilingual) | **79 / 79 passed** | `backend/.venv/Scripts/python.exe -m pytest backend/tests -v` |
| Frontend unit suite (storage, import/export, approvals, scope diff, Markdown) | **14 / 14 passed** | `node tests/frontend/run_unit_tests.mjs` |
| TypeScript check & Vite build | **PASS** | `npm run build --prefix frontend` |
| Headless Chrome CDP browser automation (`stage0`, `stage1`, `stage2`, `stage3`, `stage5`, `stage6_reliability`) | **6 / 6 scripts passed** (Stage 6 includes **12 / 12** reliability assertions) | `backend/.venv/Scripts/python.exe tests/browser/cdp_verify_stage*.py` |
| Deterministic 64-request benchmark (Basic mode) | **185/187 (98.9%)** accuracy (`requests_30.json`), **118/120 (98.3%)** combined vague/missing recall, **0** untraceable items | `backend/.venv/Scripts/python.exe scripts/benchmark.py` (writes to stdout; optional `--output <path>`) |

GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs `pytest`, `node tests/frontend/run_unit_tests.mjs`, `npm run build --prefix frontend`, and Playwright smoke (`scripts/pw_smoke.mjs`) on pushes and pull requests.

---

## Deployment on Render

BriefReady deploys as a single Docker Web Service via [Dockerfile](Dockerfile) and [render.yaml](render.yaml):
1. Stage 1 (`node:22-slim`) builds `frontend/dist` (`VITE_API_BASE_URL=""` for same-origin API calls).
2. Stage 2 (`python:3.12-slim`) installs `backend/requirements.txt`, copies `backend/app` and `frontend/dist` into `/app/backend/static` (`FRONTEND_DIST_DIR=/app/backend/static`), and starts `uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers`.
3. Configure `GROQ_API_KEY`, `GEMINI_API_KEY`, and `ALLOWED_ORIGINS` as Render secret env vars (`sync: false`) and use `/health` for health checks (`15,000`/`10,000` char limits, `65s` frontend timeout, `60 req/min` IP rate limit).

---

## Privacy & Limitations

- **Browser-only storage:** All projects, baselines, replies, and approval histories live solely in browser `localStorage` (`"storage": "none"` on `/health`)—there is no server database, user login, cloud sync, or server-side encryption at rest. Use **Export all projects (JSON)** on the Dashboard (or **Export JSON backup** in **Privacy & Data**) for backups.
- **PII redaction:** Email addresses and phone numbers are masked (`redact_pii_for_llm`) before external AI calls; client text is never echoed in `422`/`500` errors or logs, and **Do not send to AI** keeps requests out of external AI providers.
- **Heuristic impacts:** Scope-change cost, deliverable, and timeline impact notes are approximate and labelled **`estimate`**.
- **Language, date & currency honesty:** Rules target English; mixed English + Telugu/Hindi (romanised & native script) is tested on sample fixtures without silent translation, while unanchored relative dates (`"next Friday"`) and bare figures (`"50k"`) remain unresolved rather than guessed.
- **Moderated human testing:** Automated accessibility and CDP suites pass; moderated sessions with 3–5 human participants ([docs/UX_TEST_SCRIPT.md](docs/UX_TEST_SCRIPT.md)) remain pending.

---

## Documentation

- [docs/FEATURES.md](docs/FEATURES.md) — Verified feature inventory
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — System design, security controls, and storage model
- [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) — Test matrix, 6-sample Readiness comparison, and benchmark metrics
- [docs/ROADMAP.md](docs/ROADMAP.md) — Future phases and deliberately deferred items
- [docs/DISCLOSURE_AND_SUBMISSION.md](docs/DISCLOSURE_AND_SUBMISSION.md) — Timeline honesty, Round 2-to-3 fixes, demo script, and checklist
- [docs/PRESENTATION.md](docs/PRESENTATION.md) — Summary deck & architecture overview
- [docs/UX_TEST_SCRIPT.md](docs/UX_TEST_SCRIPT.md) — Usability testing protocol

---

## Goal

BriefReady keeps client scoping transparent and evidence-backed: extract what the client actually said, clarify gaps early, and require explicit user approval before any scope change updates the working brief.

**Analyse requirements. Clarify expectations. Control scope.**
