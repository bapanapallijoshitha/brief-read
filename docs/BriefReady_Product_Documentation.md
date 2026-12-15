# BriefReady — Final Product Documentation (Round 3)

Generated from verified repository documentation (`README.md`, `docs/FEATURES.md`, `docs/ARCHITECTURE.md`, `docs/TEST_RESULTS.md`, `docs/ROADMAP.md`, `docs/DISCLOSURE_AND_SUBMISSION.md`).

---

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

---

# BriefReady Feature Inventory

Every feature below is marked **Verified** (backed by automated test or browser check in Round 3) or **Not Verified**.

## 1. Core Intake & Workspace Features

| Feature | Status | Evidence |
| :--- | :--- | :--- |
| Paste client request + up to 3 follow-up replies (15,000 / 10,000 char limits) | **Verified** | `backend/tests/test_briefready.py` (`test_length_limits_consistent_on_health_and_schema`, `test_stage6_over_length_limit_rejected_422_without_echo`), `cdp_verify_stage6_reliability.py` |
| Input validation (empty, whitespace-only, over-limit without text echo) | **Verified** | `test_stage6_empty_message_rejected_422`, `test_stage6_whitespace_only_rejected_422`, `cdp_verify_stage6_reliability.py` |
| Bilingual / mixed-script low-confidence notice (Telugu & Hindi, romanised & native) | **Verified** | `test_stage6_mixed_telugu_*`, `test_stage6_mixed_hindi_*` |
| Bidirectional quote highlighting in original request & replies | **Verified** | `cdp_verify_stage0.py`, `frontend/src/components/HighlightedText.tsx` |
| Draft Brief (confirmed details only; missing/unclear stay `To be confirmed`) | **Verified** | `cdp_verify_stage1.py`, `backend/app/output_builder.py` (`build_brief`) |
| Inline Brief & Review item editing with live `/api/recompute` | **Verified** | `test_api_endpoints_and_recompute`, `frontend/src/App.tsx` |
| 3-group Checklist (Confirmed, Still to confirm, Watch out for) | **Verified** | `backend/app/output_builder.py` (`build_checklist`), `test_pet_walkers_plan_alignment_brief_checklist_flags_and_questions` |
| Multi-project workspace dashboard (Create, Switch, Rename, Archive, Delete with confirmation) | **Verified** | `cdp_verify_stage3.py`, `frontend/src/components/ProjectDashboard.tsx` |
| Spam & scam inquiry detection (offline rule detector) | **Verified** | `test_spam_and_scam_detection_offline` |

## 2. Round 3 Improvement 1 — Smart Requirement Intelligence

| Feature | Status | Evidence |
| :--- | :--- | :--- |
| Extracts deliverables/pages/features, budget, deadline, platform, style/references, content owner, revisions, DoD | **Verified** | `test_stage6_basic_mode_extracts_all_six_rule_categories`, `backend/app/lexicon.py` |
| Stable requirement IDs (`REQ-001`…) preserved across edits and replies | **Verified** | `test_stage2_stable_requirement_ids_across_edits_and_replies` |
| Normalised currency (never assumes currency on bare `50k`) & dates (`date not resolved` for unanchored relative dates) | **Verified** | `test_stage2_normalized_currency_and_date_attached_to_items_and_brief`, `cdp_verify_stage6_reliability.py` (`browser_ai_unavailable_full_journey_basic_mode`) |
| Backend verifies every quote itself (ignores model-supplied `verified` flag) | **Verified** | `test_stage1_bad_json_retries_once_then_falls_back_to_gemini_within_20s_and_ignores_verified`, `cdp_verify_stage0.py` |
| Strict fuzzy quote fallback (digits, currency, date tokens must match exactly; never marks `Confirmed`) | **Verified** | `test_stage2_fuzzy_quote_fallback_strict_on_digits_currency_dates`, `test_stage2_fuzzy_match_never_marks_confirmed_end_to_end` |
| Unverified quotes downgraded to `Assumption` / `Unclear` with `"quote not verified"`; fake quote withheld from DOM & Brief | **Verified** | `test_stage2_unverified_quote_becomes_assumption_and_hides_fake_quote`, `cdp_verify_stage0.py` (`hasFakeQuoteInDom: false`) |
| Bad JSON retried once, then provider fallback (`Groq -> Gemini -> Basic`) within 20s total budget | **Verified** | `test_stage2_bad_json_retry_succeeds_and_respects_total_budget`, `test_stage1_bad_json_retries_once_then_falls_back_to_gemini_within_20s_and_ignores_verified` |
| Basic mode rules + `"Basic mode: lower accuracy"` / provider badge (`Groq` / `Gemini` / `Basic`) | **Verified** | `cdp_verify_stage0.py`, `cdp_verify_stage2.py`, `cdp_verify_stage6_reliability.py` |

## 3. Round 3 Improvement 2 — Intelligent Risk and Clarification Engine

| Feature | Status | Evidence |
| :--- | :--- | :--- |
| Detects vague requirements, missing info, conflicts, no deadline/budget, unspecified deliverables, unclear/unlimited revisions | **Verified** | `test_stage2_risks_conflicts_revision_policy_and_readiness`, `backend/app/intelligence.py` |
| Risk cards with priority (`Critical`/`High`/`Medium`/`Low`), supporting quote(s), one-line "Why it matters", ready-to-send question, Open/Resolved status | **Verified** | `cdp_verify_stage2.py`, `frontend/src/components/WorkspacePanels.tsx` (`RiskAssessmentPanel`) |
| High risks expanded by default; Medium & Low collapsed with `aria-expanded`; Low uses non-critical info styling | **Verified** | `cdp_verify_stage2.py` |
| Side-by-side conflicts (`Statement A` vs `Statement B`), stacked on mobile; unrelated statements never flagged as conflicts | **Verified** | `cdp_verify_stage2.py`, `cdp_verify_stage5.py` (`360px` vs `1280px`), `test_stage6_unrelated_statements_never_produce_conflicts` |
| 4-state revision policy (`explicit_cap`, `unlimited`, `ambiguous`, `not_mentioned`) | **Verified** | `test_stage2_risks_conflicts_revision_policy_and_readiness` |
| Clarification questions strictly ordered High priority first on screen, Copy all, and Markdown export | **Verified** | `test_stage2_questions_strictly_high_priority_first_even_with_correction`, `run_unit_tests.mjs` (`stage6_copy_all_questions_and_markdown_keep_high_priority_first`) |
| Project Readiness score (`0–100`) with breakdown, labels (`80–100`, `50–79`, `0–49`), disclaimer, and recalculation after replies & approvals | **Verified** | `test_stage2_risks_conflicts_revision_policy_and_readiness`, `run_unit_tests.mjs` (`readiness_recalculates_after_approved_scope_change_and_keeps_questions_high_first`), `test_stage6_readiness_six_sample_comparison_no_double_counting` |

## 4. Round 3 Improvement 3 — Scope Change Management

| Feature | Status | Evidence |
| :--- | :--- | :--- |
| Baseline scope lock & reply mode choice (`Adds to the original` default vs `Replaces the full scope`) | **Verified** | `cdp_verify_stage1.py`, `test_stage1_scope_change_incremental_replace_modified_removed_estimates` |
| Labels (`Added`, `Modified`, `Removed`, `Unchanged`, `Unclear change`); incremental keeps unmentioned unchanged; replace flags omissions as `Removed` + `needs your review` | **Verified** | `test_stage1_scope_change_incremental_replace_modified_removed_estimates`, `cdp_verify_stage5.py` |
| Modified items show struck-through old value and highlighted new value + supporting client quote | **Verified** | `frontend/src/components/WorkspacePanels.tsx`, `cdp_verify_stage1.py` |
| Impact notes on deliverables, timeline, and budget labelled `estimate` | **Verified** | `test_stage1_scope_change_incremental_replace_modified_removed_estimates`, `run_unit_tests.mjs` (`stage6_approval_request_message_includes_estimate_label`) |
| Per-change `Pending` / `Approved` / `Rejected` persisted in `localStorage` with timestamps; Approved updates brief; Pending count shown | **Verified** | `cdp_verify_stage1.py`, `cdp_verify_stage3.py`, `run_unit_tests.mjs` |
| Complete change history timeline & `"Copy approval request"` button per pending change | **Verified** | `cdp_verify_stage6_reliability.py`, `frontend/src/components/WorkspacePanels.tsx` |

## 5. Supporting Storage, Export, UI & Reliability Features

| Feature | Status | Evidence |
| :--- | :--- | :--- |
| Schema-versioned JSON export & validated import (malformed/wrong-version/oversized rejected; Keep both / Skip duplicates; secrets stripped) | **Verified** | `run_unit_tests.mjs`, `cdp_verify_stage3.py` |
| Safe degradation when `localStorage` is full (`QuotaExceededError`), unavailable, or corrupted | **Verified** | `cdp_verify_stage3.py`, `cdp_verify_stage6_reliability.py`, `run_unit_tests.mjs` |
| Markdown export (project title, provider, readiness, verified quotes, risks, questions, scope history, approvals, estimates) & Print-to-PDF (hides toasts/buttons) | **Verified** | `cdp_verify_stage3.py`, `run_unit_tests.mjs` |
| Stepper (`Analyse`, `Clarify`, `Track changes`), 6 one-click samples, accessible toasts (Esc + fallback + error), system dark mode + manual override, zero horizontal overflow (`360px`/`768px`/`1280px`) | **Verified** | `cdp_verify_stage5.py` |
| Live moderated human usability sessions (3–5 participants) | **Not Verified** | Protocol ready in `docs/UX_TEST_SCRIPT.md`; human sessions pending |

---

# BriefReady System Architecture

## 1. High-Level Overview

BriefReady is a stateless single-service web application: a React + TypeScript + Vite SPA served by FastAPI (`uvicorn`), keeping all client drafts, baselines, and approval histories strictly in the user's browser (`localStorage`).

```text
+-------------------------------------------------------------------+
| Browser (React 19 + TypeScript + Vite 6 SPA)                      |
|  - App.tsx, WorkspacePanels.tsx, ProjectDashboard.tsx             |
|  - storage.ts (schema-versioned JSON backup, safeStorage helpers) |
|  - ThemeToggle.tsx (System Auto light/dark + manual override)     |
|  - Local persistence: localStorage only (no server DB)            |
+---------------------------------+---------------------------------+
                                  | Same-origin JSON over HTTPS
                                  | POST /api/analyze, /api/recompute,
                                  |      /api/v1/scope-check (/api/scope-check)
                                  v
+-------------------------------------------------------------------+
| FastAPI Backend (backend/app/main.py)                             |
|  - Security Headers (CSP, X-Frame-Options, nosniff, Referrer)     |
|  - Proxy-aware IP Rate Limiter (60 req/min) & safe 422 handler    |
|                                                                   |
|  Analysis Pipeline (backend/app/analyzer.py):                     |
|   1. normalizer.py + preprocessor.py (clean text, offsets, lang)  |
|   2. rule_engine.py + lexicon.py (deterministic Basic mode)       |
|   3. llm_adapter.py: Groq -> Gemini -> Basic (20s total budget)   |
|      - PII masking (emails/phones), 1 retry on bad JSON           |
|   4. quote_verifier.py (ignores model 'verified' flag)            |
|      - Exact NFKC match -> Confirmed/Unclear                      |
|      - Strict fuzzy fallback (exact digits/currency/dates) ->     |
|        Unclear only (never Confirmed)                             |
|      - Unverified -> Assumption ('quote not verified', no quote)  |
|   5. conflict_detector.py + intelligence.py + output_builder.py   |
|      - Conflicts, Risk report, Readiness (0-100), Traceability    |
|  Scope Guard (backend/app/scope_checker.py):                      |
|   - Incremental ('Adds to the original') vs Replace mode diff     |
+-------------------------------------------------------------------+
```

## 2. Frontend Modules (`frontend/src/`)

- `App.tsx`: Main workspace orchestrator, 3-step stepper (`Analyse`, `Clarify`, `Track changes`), 2-phase analysis (instant deterministic Baseline followed by optional AI refinement), inline Brief/Review/Question editing, double-click guards, and accessible toasts.
- `components/WorkspacePanels.tsx`: `TraceabilityPanel`, `RiskAssessmentPanel` (with collapsed Medium/Low risks), `ClientApprovalPanel`, `ScopeChangeManagementPanel` (reply modes, struck-through/highlighted diffs, Pending/Approved/Rejected controls, history timeline, `"Copy approval request"`).
- `components/ProjectDashboard.tsx`: Multi-project workspace management, browser-only storage notice, project delete confirmation dialog, JSON backup export/import UI.
- `storage.ts`: Schema-versioned (`schema_version: 1`) JSON export bundle builder (stripping any secret-shaped keys), strict pre-mutation import validation (`5 MB` max, malformed/wrong-version rejection), duplicate resolution (`keep_copy` / `skip`), and `QuotaExceededError`-safe `localStorage` wrappers.
- `api.ts`: API client with 65s fetch timeout, structured `ApiError` kinds (`offline`, `timeout`, `rate_limited`, `validation`, `server`), `SAMPLE_PRESETS` (6 one-click samples), `applyApprovedScopeChanges`, `computeEffectiveReadiness`, and `formatBriefAsMarkdown`.
- `components/ThemeToggle.tsx` & `styles.css`: System light/dark via `@media (prefers-color-scheme: dark)` (`:root:not([data-theme="light"])`), remembered manual `Auto`/`Light`/`Dark` override, forced-colors support, `prefers-reduced-motion`, and `@media print` stylesheet hiding controls/toasts.

## 3. Backend Modules (`backend/app/`)

- `main.py`: FastAPI app, routes (`/health`, `/api/analyze`, `/api/recompute`, `/api/v1/scope-check`, `/api/scope-check`, `/docs`, SPA fallback), middleware for `X-Request-ID`, security headers, and rate limiting.
- `schemas.py`: Strict Pydantic models (`MAX_REQUEST_LENGTH = 15,000`, `MAX_REPLY_LENGTH = 10,000`).
- `normalizer.py`: Control-character stripping, language/script detection (`detect_language_notice`), currency normalization (`normalize_currency_info` — never guesses currency on bare `50k`), and date normalization (`normalize_date_info` — returns `"date not resolved"` for unanchored relative dates).
- `preprocessor.py`: Preserves exact character offsets across email quotes and WhatsApp turns.
- `lexicon.py` & `rule_engine.py`: Deterministic Basic mode patterns for deliverables, page/screen counts, features, platforms, budgets, dates, content ownership, revisions, vague phrases, red flags, self-corrections, and spam/scam signals.
- `llm_adapter.py`: `Groq -> Gemini -> Basic` chain with 20s `TOTAL_LLM_BUDGET_SECONDS`, `redact_pii_for_llm`, 1 retry on `bad_json`, error classification (`quota_exhausted`, `rate_limited`, `service_unavailable`, `timeout`, `auth`, `invalid_request`, `model_unavailable`, `bad_json`), and secret redaction.
- `quote_verifier.py`: Single-message verbatim NFKC matcher + strict bounded fuzzy fallback (`_strict_token_signature` requires identical digits, currency tokens, and date tokens).
- `analyzer.py`: Orchestrates rules + AI + verification, enforces `Assumption` downgrade on unverified quotes, preserves stable IDs across edits/replies, and delegates output construction.
- `conflict_detector.py`: Detects same-deliverable contradictions across page counts, deadlines, budgets, feature inclusions/exclusions, and revisions.
- `intelligence.py` & `output_builder.py`: Builds traceability entries (`REQ-001`…), risk items (`Critical`/`High`/`Medium`/`Low`), 4-state revision policy, High-first ranked questions, Draft Brief, Checklist, and Readiness Score (`0–100`).
- `scope_checker.py`: Compares follow-up messages against the locked/working brief in `incremental` or `replace` mode, generating `Added`/`Modified`/`Removed`/`Unchanged`/`Unclear change` items with `"estimate"`-labelled impact notes.

## 4. Security & Privacy Controls

- **CSP & Security Headers:** `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'`, plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy`.
- **Prompt Injection Defense:** `<client_request>` / `<client_reply>` treated strictly as untrusted data; model prose never enters Briefs, Checklists, or Questions; model `verified` flags are ignored; every item goes through `quote_verifier.py`.
- **XSS Prevention:** Pasted HTML/script text is rendered exclusively as React text nodes and JSON strings.
- **Secret Handling:** API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`) live only on the server, are redacted from error messages/logs (`_API_KEY_LEAK_RE`), and stripped from JSON exports (`SENSITIVE_KEY_RE`).
- **Rate Limiting & Safe Validation:** 60 requests/min sliding window per client IP; 422 and 500 responses never echo client text.

---

# BriefReady Test Results & Benchmark Report

- **Date:** 2026-12-15
- **Tested Revision:** `f86feda` (`main`, 1 commit ahead of `origin/main` `d19a8d0`; plus local documentation & CI polish pending commit/push/deploy)
- **Commands & Counts:**
  - `backend\.venv\Scripts\python.exe -m pytest backend\tests -v` -> **79 / 79 passed**
  - `node tests\frontend\run_unit_tests.mjs` -> **14 / 14 passed**
  - `npm.cmd run build --prefix frontend` (`tsc -b && vite build`) -> **PASS** (0 TypeScript errors, bundle built)
  - `backend\.venv\Scripts\python.exe tests\browser\cdp_verify_stage0.py` -> **PASS**
  - `backend\.venv\Scripts\python.exe tests\browser\cdp_verify_stage1.py` -> **PASS**
  - `backend\.venv\Scripts\python.exe tests\browser\cdp_verify_stage2.py` -> **PASS**
  - `backend\.venv\Scripts\python.exe tests\browser\cdp_verify_stage3.py` -> **PASS**
  - `backend\.venv\Scripts\python.exe tests\browser\cdp_verify_stage5.py` -> **PASS**
  - `backend\.venv\Scripts\python.exe tests\browser\cdp_verify_stage6_reliability.py` -> **PASS (12 / 12 checks)**
  - `backend\.venv\Scripts\python.exe scripts\benchmark.py` -> **PASS** (`0` untraceable across 64 requests; `185/187 = 98.9%` on `requests_30.json`; `118/120 = 98.3%` combined vague/missing recall; prints to stdout without overwriting `docs/TEST_RESULTS.md` unless `--output` is passed)

## 1. Round 3 Verification Matrix

| Test | Type | Input | Expected | Actual | Result |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `test_stage1_bad_json_retries_once_then_falls_back_to_gemini_within_20s_and_ignores_verified` | pytest | Groq returns invalid JSON; Gemini returns `"$9,999 guaranteed"` with `verified: true` | Groq retried once (2 calls), falls back to Gemini within 20s; `verified` ignored; quote downgraded to `assumption` (`quote=None`) | 2 Groq calls, 1 Gemini call, `provider="gemini"`, `status="assumption"`, `quote_verified=False`, `quote=None` | **PASS** |
| `test_stage2_fuzzy_quote_fallback_strict_on_digits_currency_dates` | pytest | Altered digits/currency/dates vs punctuation tweaks | Altered digits/currency/dates rejected; minor wording tweak gets `fuzzy` only | Strict signature rejected altered numbers/dates; matched wording tweak as `fuzzy` | **PASS** |
| `test_stage2_fuzzy_match_never_marks_confirmed_end_to_end` | pytest | Model returns near-match quote | Downgraded to `unclear` with `"quote not verified"`, never `confirmed` | `status="unclear"`, `quote_flag="quote not verified"` | **PASS** |
| `test_stage2_normalized_currency_and_date_attached_to_items_and_brief` | pytest | `"budget 50k, launch by next Friday"` vs `"Rs 50,000"`, `"$500"`, `"in 2 weeks"` | `50k` currency never assumed (`None`); `next Friday` shows `"date not resolved"`; explicit values normalized | Exact match on items and Brief fields | **PASS** |
| `test_stage2_stable_requirement_ids_across_edits_and_replies` | pytest | Initial request + edit/reply | Existing `id` and `REQ-xxx` preserved | IDs preserved across recompute & reply | **PASS** |
| `test_stage2_risks_conflicts_revision_policy_and_readiness` | pytest | Contradictory pages, 4 revision states, 3 readiness tiers | Conflicts return both quotes; 4 revision states distinct; readiness `80-100` / `50-79` / `0-49` & recalculates | All assertions passed | **PASS** |
| `test_stage2_questions_strictly_high_priority_first_even_with_correction` | pytest | `"Website. Deadline 10 December. Actually ASAP."` | High questions before Medium/Low even with correction | Strict `high -> medium -> low` order in list & templates | **PASS** |
| `test_stage1_scope_change_incremental_replace_modified_removed_estimates` | pytest | Incremental vs Replace reply modes | Incremental keeps unmentioned unchanged; Replace flags omissions `Removed` (`needs_review`); `"estimate"` labels | Exact counts, labels, `"estimate"` notes | **PASS** |
| `test_stage6_empty_message_rejected_422` & `test_stage6_whitespace_only_rejected_422` | pytest | `""` and `"   \n\t  "` | HTTP 422 validation error | HTTP 422 | **PASS** |
| `test_stage6_over_length_limit_rejected_422_without_echo` | pytest | 15,050-char request & 10,050-char reply | HTTP 422 without echoing client text | HTTP 422; secret marker absent from body | **PASS** |
| `test_stage6_emoji_and_special_characters_preserved` | pytest | Emojis + `₹50,000` + quotes | Preserved intact; normalized budget & date | `INR 50,000` extracted; emojis preserved | **PASS** |
| `test_stage6_pasted_html_script_returned_as_plain_text` | pytest | `<script>...</script><img onerror=...>` | Returned safely as plain text | Preserved as plain text string | **PASS** |
| `test_stage6_mixed_telugu_romanised_basic_and_mocked_ai` | pytest | Mixed English + romanised Telugu (`kavali`, `twaraga`, `vaddu`, `shayad`, `50k`) | Low-confidence notice; exact quotes; no silent translation; `50k` currency not assumed | All assertions passed in Basic & mocked AI | **PASS** |
| `test_stage6_mixed_telugu_native_script_basic_and_mocked_ai` | pytest | Mixed English + Telugu script (`కావాలి త్వరగా`, `బహుశా తర్వాత`) | Exact quotes preserved; unverified translation downgraded to `assumption` | All assertions passed in Basic & mocked AI | **PASS** |
| `test_stage6_mixed_hindi_romanised_basic_and_mocked_ai` | pytest | Mixed English + romanised Hindi (`chahiye jaldi`, `shayad blog`, `50k`) | Low-confidence notice; exact quotes; `50k` currency not assumed | All assertions passed in Basic & mocked AI | **PASS** |
| `test_stage6_mixed_hindi_native_script_basic_and_mocked_ai` | pytest | Mixed English + Devanagari Hindi (`चाहिए जल्दी`, `शायद बाद में`, `₹25,000`) | Exact quotes preserved; `INR 25,000` parsed; unverified quote downgraded | All assertions passed in Basic & mocked AI | **PASS** |
| `test_stage6_basic_mode_extracts_all_six_rule_categories` | pytest | Budget, date, page count, platform, revisions, vague phrase in Basic mode | All 6 categories extracted accurately | Confirmed 5 fields + unclear `visual_style` | **PASS** |
| `test_stage6_readiness_six_sample_comparison_no_double_counting` | pytest | 6 sample briefs | `Clear >= 80`, `Vague < 50`, 9 core weights sum to 100 without double-counting | `sum == 100`, monotonic ordering | **PASS** |
| `test_stage6_unrelated_statements_never_produce_conflicts` | pytest | Distinct deliverables (website vs mobile app) | 0 conflicts | `res.conflicts == []` | **PASS** |
| `test_round3_fix_dental_clinic_workflow`, `test_round3_fix_ecommerce_clothing_workflow`, `test_round3_fix_portfolio_scope_change_workflow`, `test_round3_fix_scope_check_edge_cases`, `test_round3_fix_llm_coercion_performance_and_portfolio_scope` | pytest | Dental clinic, e-commerce performance/tentative scope, portfolio page add/remove/budget, scope edge cases & LLM overrides | Accurate page classification, performance separation, exact portfolio diffs, LLM coercion safety | All 5 regression suites passed | **PASS** |
| `test_general_categories_security_a11y_integrations_pricing_and_non_exclusion_idioms`, `test_general_trailing_negations_transitions_and_replace_mode_pages`, `test_general_llm_reconciliation_blocks_resurrection_context_and_override` | pytest | Security/a11y/integrations, non-exclusion idioms (`no later than`), transitions, replace-mode removals, LLM anti-resurrection | Confirmed idioms, exact page transitions/removals, retracted claims blocked | All 3 generalized logic suites passed | **PASS** |
| `export_import_round_trip` & `export_bundle_strips_secrets` | frontend unit | Project bundle + `apiKey: "gsk_EXAMPLE_NOT_A_REAL_KEY"` | Schema v1 round-trip intact; secrets stripped | Secret absent; project fields restored | **PASS** |
| `malformed_wrong_version_oversized_rejected` & `duplicate_project_handling_never_overwrites` | frontend unit | Corrupt JSON, wrong version, >5 MB, duplicate IDs | Rejected without touching data; `keep_copy` / `skip` never overwrite | All assertions passed | **PASS** |
| `storage_unavailable_and_quota_exceeded_safe` & `stage6_corrupted_storage_does_not_crash_export_import` | frontend unit | Throwing `QuotaExceededError` & corrupt JSON store | Graceful `{ok: false, quotaExceeded: true}` and non-crashing error | All assertions passed | **PASS** |
| `markdown_export_contains_provider_readiness_history_approvals_estimates_and_verified_quotes_only` | frontend unit | Analyzed project with verified & unverified quotes + scope approvals | Includes title, provider, readiness, verified quotes only, risks, questions, history, approvals, `"estimate"` | All assertions passed | **PASS** |
| `approved_scope_change_updates_brief_while_rejected_does_not` | frontend unit | 1 Approved + 1 Rejected scope change | Approved updates brief; Rejected stays in history only | Brief deadline updated; blog omitted | **PASS** |
| `readiness_recalculates_after_approved_scope_change_and_keeps_questions_high_first` | frontend unit | Approved budget scope change + mixed priority questions | Readiness recalculates; questions High->Medium->Low | Score updated; High before Low | **PASS** |
| `stage6_copy_all_questions_and_markdown_keep_high_priority_first` & `stage6_approval_request_message_includes_estimate_label` & `stage6_six_sample_presets_match_required_labels` | frontend unit | Ranked questions, scope item, `SAMPLE_PRESETS` | High-first text, `(estimate)` tag, exact 6 sample labels | All assertions passed | **PASS** |
| `round3_fix_portfolio_page_scope_and_traceability_history` & `general_consecutive_replies_replacement_and_partial_approvals` | frontend unit | Multi-page portfolio changes, consecutive replies, replace-mode omissions, partial approvals | Portfolio preserved, `Added`/`Removed` pages, pending items kept after partial approval | All assertions passed | **PASS** |
| `cdp_verify_stage0.py` | browser (CDP) | Fabricated Groq quote on built SPA (CSP active) | Assumption badge, `"quote not verified"`, fake quote absent from DOM | `hasFakeQuoteInDom: false`, `reviewCardCount: 1` | **PASS** |
| `cdp_verify_stage1.py` | browser (CDP) | Lock baseline -> scope check -> Approve 1, Reject 1 -> reload | Approved updates brief, Rejected stays in history, survives reload | `pressedStates: ["Approved", "Rejected"]` | **PASS** |
| `cdp_verify_stage2.py` | browser (CDP) | `Contradictory requirements` sample in Basic mode | High risks visible; Medium/Low collapsed (`aria-expanded="false"`); side-by-side conflicts; disclaimer | All checks passed | **PASS** |
| `cdp_verify_stage3.py` | browser (CDP) | Markdown export, JSON export, Delete confirm, bad import reject, re-import, Print media, `QuotaExceededError` | Safe restore; print hides toast/header; quota warning shown & app usable | All 10 sub-checks passed | **PASS** |
| `cdp_verify_stage5.py` | browser (CDP) | Stepper, 6 samples, Esc toast, Groq->Gemini toast, system dark + Light override, viewports `360/768/1280` | Labels `Analyse/Clarify/Track changes`, 6 samples work, 0 horizontal overflow, conflicts stack at `360px` | All checks passed | **PASS** |
| `cdp_verify_stage6_reliability.py` | browser (CDP) | 12 checks: empty, whitespace, >15k, emoji, XSS, double-clicks, refresh none/data/mid-flight, slow 504+Retry, corrupt storage, Basic journey, `/docs`+CSP | Zero crashes, zero duplicates, zero XSS execution, Retry recovers, routes/headers/docs 200 | **12 / 12 PASS** |

## 2. Six-Sample Readiness Score Comparison

Comparison between the existing 9-field weighted Readiness Score (`compute_readiness_score`) and the alternative 7-category quality rubric (`compute_quality_categories`, where `project_type` and `features` appear in multiple categories):

| Sample | Existing Score (Kept) | Grade Label | Alternative Rubric Sum | Observation |
| :--- | ---: | :--- | ---: | :--- |
| Clear requirements | **100** | More details confirmed | 90 | Alternative penalizes `platform_or_stack`/`integrations` even when optional. |
| Missing budget | **75** | Clarification recommended | 60 | Existing score deducts cleanly (`-10` budget, `-8` style, `-7` DoD) without double-counting. |
| Vague requirements | **21** | Significant details unresolved | 20 | Both place in lowest tier (`0-49`). |
| Contradictory requirements | **40** | Significant details unresolved | 34 | Existing score cleanly applies `-8` conflict penalty. |
| Scope-creep reply (baseline) | **67** | Clarification recommended | 60 | Clear mid-tier score before scope check. |
| No-change reply (baseline) | **67** | Clarification recommended | 60 | Consistent baseline score. |

**Decision:** Keep the existing 9-field Readiness Score because it avoids double-counting `project_type`/`features` and does not penalize simple projects for unmentioned optional tech stack/integration fields.

## 3. Deterministic Rule-Engine Benchmark (`scripts/benchmark.py`)

Measured across 64 requests (`use_llm=False`, offline, commit `f86feda`, 2026-12-15):

- **Untraceable Confirmed/Unclear items across all 64 requests:** **0**
- **Combined Vague / Missing recall:** **118 / 120 (98.3%)**
- **30-Request Set (`requests_30.json`):** **185 / 187 (98.9%)** accuracy, **74 / 76 (97.4%)** vague/missing recall, avg **2.1 ms** / max **20.3 ms**
- **Unseen 10-Request Set (`unseen_10.json`):** **58 / 60 (96.7%)** accuracy, **25 / 25 (100.0%)** vague/missing recall, avg **2.0 ms** / max **3.5 ms**
- **Self-Corrections Set (`corrections_set.json`):** **11 / 11 (100.0%)** accuracy, **3 / 3 (100.0%)** superseded recall
- **Follow-Up Set (`followup_20.json`):** **71 / 71 (100.0%)** accuracy, **17 / 17 (100.0%)** vague/missing recall, **6 / 6 (100.0%)** superseded recall

---

# BriefReady Product Roadmap

## Delivered in Round 3 (Current State)

1. **Smart Requirement Intelligence:** Code-verified quotes ignoring model `verified` flags, strict fuzzy matching (never `Confirmed`), `Assumption` downgrade with `"quote not verified"`, currency/date normalization without guessing, stable requirement IDs, and deterministic Basic mode.
2. **Risk & Clarification Engine:** Risk detection across missing info, vague wording, conflicts, and revisions (4 states); collapsible Medium/Low risks; side-by-side conflicts; High-first question ranking; Project Readiness (`0–100`) with recalculation.
3. **Scope Change Management:** Baseline locking, `"Adds to the original"` vs `"Replaces the full scope"`, `Added`/`Modified`/`Removed`/`Unchanged` diffs with `"estimate"` impact notes, `Pending`/`Approved`/`Rejected` persistence, brief updates on approval, change history, and `"Copy approval request"`.
4. **Backup, Export & Polish:** Schema-versioned JSON backup/import, storage quota/corruption resilience, Markdown + Print-to-PDF exports, `Analyse -> Clarify -> Track changes` stepper, 6 one-click samples, accessible toasts, system light/dark theme, and 0 horizontal scroll (`360–1280px`).

## Realistic Future Phases

### Phase 1 — Validation & Real-World Usability
- Complete moderated usability walkthroughs (3–5 participants using `docs/UX_TEST_SCRIPT.md`) and incorporate copy/layout refinements.
- Expand benchmark evaluation sets for multi-deliverable agency RFPs and multi-turn email threads.

### Phase 2 — Freelancer Workflow Extensions
- Custom workspace templates (e.g., Web App, Mobile App, Brand Design, Copywriting) with editable default checklists and revision-policy presets.
- Optional export adapters (e.g., structured JSON/CSV task import for project trackers) without adding server-side storage.

### Phase 3 — Opt-In Collaboration & Localization
- **Optional Cloud Sync (Opt-in):** Encrypted user-controlled sync across devices for freelancers who want multi-device backup while keeping browser-only mode as the zero-account default.
- **Wider Language Support:** Expand deterministic rules and date/currency normalizers beyond English + basic Telugu/Hindi cues to additional regional and international languages.

## Deliberately Dropped / Deferred Items

| Item | Decision | Reason |
| :--- | :--- | :--- |
| **Shareable client links** | Dropped | Would require server-side database persistence, auth/token management, and data retention—conflicting with BriefReady's zero-database privacy design. |
| **Voice input** | Dropped | Adds browser permission/audio complexity and transcription error risks outside core text intake reliability. |
| **Generated server/binary PDF export** | Dropped | Replaced by clean Print-to-PDF (`@media print` hiding toasts/controls) plus full Markdown (`.md`) export, avoiding heavy headless/PDF runtime dependencies. |
| **Radix UI / State-management refactor** | Skipped | Existing accessible custom UI primitives (`components/ui/index.tsx`) and React state + `localStorage` already pass keyboard, ARIA, and reload persistence checks without adding bundle weight. |
| **Optional cloud sync** | Deferred to Phase 3 | Kept browser-only with JSON export/import backup to preserve zero-account, zero-DB operation in Round 3. |
| **Wider language support** | Deferred to Phase 3 | Focused Round 3 on honest handling (exact quotes, no silent translation, low-confidence notice) for mixed English + Telugu/Hindi. |

---

# BriefReady — Disclosures, Round 3 Evidence, Demo Script & Final Checklist

Prepared for Round 3 (The Finish) — Team **HackAgnt** (Solo: Bapanapalli Lakshmi Narasimha Joshitha, Vignans Foundation for Science, Technology and Research).

---

## 1. Timeline Honesty (Before Round 3 vs Built During Round 3)

No git history was altered or rewritten. Every commit hash and timestamp below comes verbatim from `git log`:

### Built Before Round 3 (Round 1 & Round 2)
- `d031876` (`2026-12-07 13:18:19 +0530`) — Initial BriefReady intake platform with quote verifier, reply diff, scope check, spam detection, and 30/10/4/20 datasets.
- `38c8330` & `5085c8e` (`2026-12-07 22:12–22:31 +0530`) — Traceability dashboard, risk report, questions 2.0, approval workflow, multi-project workspaces.
- `fe1a665` (`2026-12-08 13:17:17 +0530`) — Single-service Docker and Render free-tier deployment serving React SPA + FastAPI.
- `7c19bdf`, `96c9f2c`, `8eb1a7f`, `cfd8675` (`2026-12-08 13:49–18:34 +0530`) — Gemini Interactions + `generate_content` fallback hardening and safe error sanitization.
- `cc92d04`, `8047248`, `b45de75` (`2026-12-08 19:00–19:58 +0530`) — Groq primary + Gemini secondary + Basic fallback integration, INFO telemetry, security headers, accessibility, and Round 2 docs.

### Built & Verified During Round 3
- `c5f4726` (`2026-12-12 00:52:54 +0530`) — Evidence verification, `Assumption` status (`quote not verified`), strict fuzzy matching, currency/date normalisation, stable IDs.
- `2aa33e3` (`2026-12-12 00:53:48 +0530`) — Lowered total cross-provider AI time limit to `20.0s` before Basic fallback.
- `8759f67` (`2026-12-12 01:08:46 +0530`) — Scope change reply modes (`Adds to the original` vs `Replaces the full scope`), Pending/Approved/Rejected decisions, brief updates.
- `c55e142` (`2026-12-12 01:14:33 +0530`) — Collapsible Medium/Low risks (`aria-expanded`), side-by-side conflicts, 4-state revision policy, Readiness recalculation.
- `f5a9605` (`2026-12-12 01:29:42 +0530`) — Schema-versioned JSON export/import, storage safety (`QuotaExceededError`), Markdown export.
- `806fde9` (`2026-12-13 22:10:47 +0530`) — Bad-JSON retry + Gemini fallback within 20s, ignoring model `verified` flag, clean normalizer.
- `40faa23` (`2026-12-13 22:17:58 +0530`) — Strict High-first question ordering across screen, Copy all, and Markdown export.
- `4855aa8` (`2026-12-13 22:19:54 +0530`) — Browser verification cleanup and scope change management verification.
- `35ba041` (`2026-12-14 20:17:15 +0530`) — Stage 4: Print-to-PDF hiding of toasts/buttons, verified-only quotes in Markdown, browser storage quota check.
- `993fe74` (`2026-12-14 22:18:30 +0530`) — Stage 5: `Analyse -> Clarify -> Track changes` stepper, 6 one-click samples, Esc/fallback/error toasts, system `@media (prefers-color-scheme: dark)` + Light/Dark override, mobile sample visibility.
- `df13519` (`2026-12-14 23:01:24 +0530`) — Stage 6: Double-click guards, 12 browser reliability checks (`cdp_verify_stage6_reliability.py`), mixed-language Telugu & Hindi tests (romanised & native, Basic & mocked AI), full Round 3 documentation & fresh-clone verification.
- `b9b830d` (`2026-12-14 23:39:54 +0530`) — Improved requirement intelligence and scope tracking across dental clinic, e-commerce, and portfolio workflows.
- `d19a8d0` (`2026-12-15 18:37:08 +0530`) — Fixed requirement coercion, removal classification, and scope tab synchronization.
- `f86feda` (`2026-12-15 20:05:34 +0530`) — Generalized rule idioms/security/a11y/performance extraction, LLM reconciliation guards, multi-page transition/replacement diffs, dialog focus restoration, narrow-viewport grid responsiveness, and updated `79` pytest / `14` frontend unit verification (committed locally; 1 commit ahead of `origin/main`, **not yet pushed or deployed**).
- Local release polish (on top of `f86feda`, **not yet committed, pushed, or deployed**) — Prevented `scripts/benchmark.py` from overwriting `docs/TEST_RESULTS.md` by default, added `node tests/frontend/run_unit_tests.mjs` to GitHub Actions CI, and synchronized documentation & Product PDF with `f86feda`.

---

## 2. Round 3 Improvements: Promise, Implementation, Evidence

| Improvement | Where It Appears in the App | Automated Tests (pytest & frontend unit) | Browser Check (CDP) | Live Result |
| :--- | :--- | :--- | :--- | :--- |
| **Improvement 1 — Smart Requirement Intelligence:** extracts and verifies client requirements using original message quotes; helps users distinguish confirmed details from assumptions and missing information | `Review` tab (`Assumption`, `Confirmed`, `Unclear`, `Missing` chips + `quote not verified` + Normalized badges), `Traceability` tab (`REQ-001`…), `Brief` tab (`To be confirmed` for unverified/missing), header provider badge (`Groq` / `Gemini` / `Basic mode: lower accuracy`) | `test_stage1_bad_json_retries_once_then_falls_back_to_gemini_within_20s_and_ignores_verified`, `test_stage2_unverified_quote_becomes_assumption_and_hides_fake_quote`, `test_stage2_fuzzy_match_never_marks_confirmed_end_to_end`, `test_stage2_normalized_currency_and_date_attached_to_items_and_brief`, `test_stage2_stable_requirement_ids_across_edits_and_replies`, `test_stage6_basic_mode_extracts_all_six_rule_categories`, `test_general_categories_security_a11y_integrations_pricing_and_non_exclusion_idioms` | `cdp_verify_stage0.py` (`hasFakeQuoteInDom: false`, `assumptionBadgeCount: 2`), `cdp_verify_stage5.py`, `cdp_verify_stage6_reliability.py` (`date not resolved`) | Verified locally on built single-service CSP build; pending commit/push and live Render verification |
| **Improvement 2 — Intelligent Risk and Clarification Engine:** detects vague requirements, contradictions and project risks, then generates prioritised client questions; helps freelancers clarify expectations before starting work | `Risk` tab (High/Critical visible, Medium/Low collapsed with `aria-expanded`, revision policy badge, one-line `"Why it matters"`, ready-to-send question), `Review` tab (side-by-side `Statement A` / `Statement B` conflicts), `Questions` tab (High-first ordering, `"Copy message preview"` / `"Copy all"`), `Project Readiness` card with disclaimer & breakdown | `test_stage2_risks_conflicts_revision_policy_and_readiness`, `test_stage2_questions_strictly_high_priority_first_even_with_correction`, `test_stage6_readiness_six_sample_comparison_no_double_counting`, `test_stage6_unrelated_statements_never_produce_conflicts`, `test_round3_fix_dental_clinic_workflow`, `test_round3_fix_ecommerce_clothing_workflow`, `stage6_copy_all_questions_and_markdown_keep_high_priority_first` | `cdp_verify_stage2.py` (collapsed Medium/Low toggles, side-by-side conflicts, readiness disclaimer), `cdp_verify_stage5.py` (mobile conflict stacking at `360px`) | Verified locally on built single-service app; pending commit/push and live Render verification |
| **Improvement 3 — Scope Change Management:** tracks changes in client replies, highlights modified requirements and supports approval decisions; helps users avoid misunderstandings and unexpected scope increases | `Scope` tab (Baseline badge, `"Adds to the original"` vs `"Replaces the full scope"` radio, `Added`/`Modified`/`Removed`/`Unchanged`/`Unclear change` badges, struck-through old + highlighted new values, `"estimate"` impact notes, `Pending`/`Approved`/`Rejected` buttons, `"Copy approval request"`, Complete Change History), `Brief` tab (updated by Approved only) | `test_stage1_scope_change_incremental_replace_modified_removed_estimates`, `test_stage1_approval_decisions_schema_and_risk_severity_counts`, `test_round3_fix_portfolio_scope_change_workflow`, `test_general_trailing_negations_transitions_and_replace_mode_pages`, `approved_scope_change_updates_brief_while_rejected_does_not`, `readiness_recalculates_after_approved_scope_change_and_keeps_questions_high_first`, `round3_fix_portfolio_page_scope_and_traceability_history`, `general_consecutive_replies_replacement_and_partial_approvals` | `cdp_verify_stage1.py` (Approve 1, Reject 1, reload persistence, Brief update), `cdp_verify_stage3.py`, `cdp_verify_stage5.py` (`Scope-creep reply`, `No-change reply`), `cdp_verify_stage6_reliability.py` | Verified locally on built single-service app; pending commit/push and live Render verification |

---

## 3. Round 2 Problems and Round 3 Fixes

| Round 2 Problem | Round 3 Fix | Evidence |
| :--- | :--- | :--- |
| Unverified quotes silently dropped without telling the user | Unverified quotes are now converted to `status="assumption"` with `quote=None`, `quote_verified=False`, and `quote_flag="quote not verified"`, never shown in highlights or Brief | `analyzer.py` lines 483–512; `test_stage2_unverified_quote_becomes_assumption_and_hides_fake_quote`; `cdp_verify_stage0.py` |
| Scope approval status fixed to `"pending"` | Per-item `Pending` / `Approved` / `Rejected` buttons persisted in `localStorage` with timestamps & decision log; `Approved` updates working Brief & Readiness | `App.tsx` (`handleUpdateScopeItemDecision`), `WorkspacePanels.tsx`; `cdp_verify_stage1.py`; `run_unit_tests.mjs` |
| No `Assumption` status | Added `"assumption"` to `ItemStatus`, `DisplayStatus`, `StatusBadge`, Review filter chips, Traceability metrics, and Readiness (`0.2` weight factor) | `schemas.py`, `ui/index.tsx`, `output_builder.py`, `cdp_verify_stage0.py` |
| No JSON backup or restore | Added schema-versioned (`schema_version: 1`) JSON export (secrets stripped) & pre-validated JSON import (`5 MB` limit, Keep both / Skip duplicate modal) | `storage.ts`, `ProjectDashboard.tsx`, `run_unit_tests.mjs`, `cdp_verify_stage3.py` |
| Medium / Low risks always expanded | High/Critical risks visible by default; Medium & Low collapsed by default behind `aria-expanded` toggle buttons; Low uses non-critical styling | `WorkspacePanels.tsx` (`RiskAssessmentPanel`), `cdp_verify_stage2.py` |
| Conflict quotes not side by side | Added `.conflict-quotes-grid` displaying `Statement A` and `Statement B` in 2 columns on desktop and stacked 1 column on `<=720px` mobile | `App.tsx`, `styles.css`, `cdp_verify_stage2.py`, `cdp_verify_stage5.py` |
| No mixed-language tests | Added 4 dedicated pytest suites covering English mixed with romanised & native-script Telugu and Hindi in both Basic mode and mocked AI | `test_stage6_mixed_telugu_romanised_basic_and_mocked_ai`, `test_stage6_mixed_telugu_native_script_basic_and_mocked_ai`, `test_stage6_mixed_hindi_romanised_basic_and_mocked_ai`, `test_stage6_mixed_hindi_native_script_basic_and_mocked_ai` |

---

## 4. Changes From the Original Round 3 Plan

| Original Plan | What Changed | Reason |
| :--- | :--- | :--- |
| Radix UI + state-management refactor | **Skipped** | Existing accessible custom UI components (`components/ui/index.tsx`) and React state + `localStorage` already satisfied keyboard navigation, ARIA roles, and reload persistence without adding bundle bloat or refactor risk. |
| Shareable client links & voice input | **Dropped** | Share links require server DB storage/auth (breaking BriefReady's zero-DB privacy design); voice input adds browser permission & transcription failure modes outside text intake reliability. |
| Alternative 7-category quality rubric as main score | **Kept existing 9-field Readiness Score** | 6-sample comparison (below and in `TEST_RESULTS.md`) proved the alternative rubric double-counts `project_type` and `features` across categories and penalizes simple briefs for optional stack/integration fields. |
| 4-step bar (`Paste -> Review -> Send questions -> Add reply`) | **Mapped to 3-step bar (`Analyse -> Clarify -> Track changes`)** | Cleaner alignment with the three core workflow phases while preserving click-to-focus/scroll navigation. |
| Generated server/binary PDF export | **Print-to-PDF (`@media print`) + Markdown (`.md`)** | `@media print` renders a dedicated clean brief/checklist/questions sheet while hiding toasts and buttons, avoiding heavy PDF generation dependencies. |
| Resolve relative dates automatically | **Show `"date not resolved"` unless `reference_date` supplied** | Guessing today's date in stateless API calls or ambiguous client messages risks wrong deadline commitments (`normalizer.py`). |
| Assume currency on bare numbers (e.g., `50k` -> `INR`) | **Never assume currency (`50,000 (currency unspecified)`)** | Bare `50k` could mean USD, INR, EUR, or GBP depending on client locale; currency must be explicitly stated. |

---

## 5. Before / After Summary (Round 1/2 vs Round 3)

| Area | Round 1 / Round 2 | Round 3 (Current) |
| :--- | :--- | :--- |
| **Unverified AI quotes** | Silently dropped | Shown as `Assumption` with `"quote not verified"`, quote withheld from Brief & DOM |
| **Fuzzy quote matches** | Basic matching | Strict signature on digits/currency/dates; fuzzy never produces `Confirmed` |
| **Cross-provider AI budget** | 45s budget | Bounded 20s total budget (`Groq -> Gemini -> Basic`), 1 bad-JSON retry |
| **Risks & conflicts** | Flat list, inline conflicts | High visible; Medium/Low collapsed (`aria-expanded`); side-by-side conflicts stacking on mobile; 4-state revision policy |
| **Scope change tracking** | Single mode, pending-only | `"Adds to the original"` vs `"Replaces the full scope"`, `Added`/`Modified`/`Removed`/`Unchanged`, `Pending`/`Approved`/`Rejected` updating Brief & Readiness |
| **Backup & resilience** | LocalStorage only | Schema-v1 JSON export/import, duplicate handling, QuotaExceeded warning, corrupted storage recovery |
| **UI & Testing** | 4-step bar, 48 pytest | 3-step (`Analyse`, `Clarify`, `Track changes`), 6 required samples, Esc/fallback toasts, system dark mode, 79 pytest + 14 unit + 6 CDP suites |

---

## 6. Two-to-Three Minute Demo Script (8 Steps)

1. **Open workspace & explain privacy (15s):** Point out the single-line header (`BriefReady`, `Dashboard`, `Basic mode` / AI status badge, `Auto/Light/Dark` theme toggle), the 3-step bar (`Analyse -> Clarify -> Track changes`), and the `"Saved in this browser only"` notice.
2. **Load `Vague requirements` sample (20s):** Click **Vague requirements**. Show that `"modern"` and `"quickly"` are flagged `Unclear` with exact quotes, while missing scope/budget/deadline stay `To be confirmed`, and Readiness is low (`21/100`).
3. **Inspect `Contradictory requirements` & Risk collapse (25s):** Click **Contradictory requirements** (via `Samples (6)`). Open **Review** to show side-by-side `Statement A` (`"single-page"`) vs `Statement B` (`"5 pages"`), plus superseded `"No login needed"`. Open **Risk** to show High risks expanded and Medium/Low collapsed cleanly.
4. **Copy prioritised questions (15s):** Open **Questions** (High-priority conflict & missing scope questions appear first) and click **Copy questions to send** — note the accessible toast and `Clarify` step check.
5. **Test `Clear requirements` & Lock baseline (20s):** Load **Clear requirements** (`100/100`), inspect normalized budget (`USD 1,500`) and date (`2026-12-20`), open **Brief**, and click **Lock brief as approved**.
6. **Track Scope Creep & Approve/Reject (30s):** Open **Scope**, run a follow-up message (`"Also add a blog page and change budget to $2,000"` in `"Adds to the original"` mode). Show `Added` and `Modified` (old struck through -> new highlighted) with `"estimate"` impact notes. Approve one change, Reject the other, click **Copy approval request** on a pending item, and show **Brief** updated only by the Approved change.
7. **Reload & Backup/Restore (20s):** Reload the page to prove persistence, switch to **Dashboard**, click **Export all projects (JSON)**, delete a project with confirmation, and **Import projects (JSON)** back safely.
8. **Export Markdown & Print-to-PDF (15s):** Open **Brief**, export `.md` (showing provider, readiness, verified quotes, risks, questions, scope history with timestamps and estimates), and preview Print-to-PDF (controls and toasts hidden).

---

## 7. Known Limitations

1. **Language coverage:** Deterministic extraction patterns target English first (with specific cue rules and mixed-language handling for romanised and native-script Telugu and Hindi); other languages receive a low-confidence notice and rely on user editing or verified AI extraction.
2. **Free-tier cold start:** On Render's free tier (`briefready-jmpz.onrender.com`), an idle service may take 20–60s to wake on the first HTTP request.
3. **Browser-only persistence:** All projects, baselines, and approval histories live in browser `localStorage` with no server database or cross-device sync; clearing browser site data removes unsaved projects unless exported as JSON.
4. **Basic mode nuance:** Without AI keys, unusual idiomatic phrasing outside deterministic patterns stays `Missing` or `Unclear` until manually edited.
5. **Moderated human usability sessions:** Automated accessibility, viewport, and CDP journey checks pass, while live moderated sessions with 3–5 human participants (`docs/UX_TEST_SCRIPT.md`) remain pending.

---

## 8. Final Testing Checklist

| Check | Status | Notes / Evidence |
| :--- | :--- | :--- |
| Backend pytest suite (`79/79`) | **PASS** | `backend/.venv/Scripts/python.exe -m pytest backend/tests -v` |
| Frontend unit tests (`14/14`) | **PASS** | `node tests/frontend/run_unit_tests.mjs` |
| TypeScript & Vite production build | **PASS** | `npm.cmd run build --prefix frontend` |
| Browser Stage 0–5 CDP suites (`stage0`, `stage1`, `stage2`, `stage3`, `stage5`) | **PASS** | Single-service FastAPI + `frontend/dist` with CSP active |
| Browser Stage 6 reliability CDP suite (`12/12`) | **PASS** | `tests/browser/cdp_verify_stage6_reliability.py` |
| Secret scan (repo, Round 3 commits, built JS bundle, `.env` ignored) | **PASS** | Zero leaked credentials |
| Fresh-clone README verification (at `df13519`) | **PASS** | Earlier fresh-clone setup check passed; re-check after commit if README steps change |
| Render live deployment health & workflow check (`https://briefready-jmpz.onrender.com/`) | **NOT VERIFIED for `f86feda`** | Commit `f86feda` (plus local doc/CI polish) is not yet pushed or deployed to Render (`origin/main` is `d19a8d0`); verify `/health` and workflow after push |
| Live moderated human usability sessions (3–5 participants) | **NOT VERIFIED** | Protocol ready in `docs/UX_TEST_SCRIPT.md` |

---

## 9. Disclosures (AI Assistance & Open-Source Licenses)

- **Backend:** FastAPI, Pydantic, Uvicorn (MIT/BSD); `httpx` (BSD); `google-genai` (Apache-2.0); `python-dotenv`, `pytest` (BSD/MIT).
- **Frontend:** React, React DOM, Vite, TypeScript (MIT); `lucide-react` (ISC).
- **AI Coding Assistance:** Workspace coding assistance (Antigravity / Gemini) was used during implementation, verification, and documentation; every rule, test, and output was executed and inspected locally.

---
