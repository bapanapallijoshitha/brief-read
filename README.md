# BriefReady

**Honest client-request intake for freelancers and small teams.**

BriefReady turns one pasted client message or email into a reviewed, editable draft brief—separating **Confirmed** requirements from **Unclear** wording and **Missing** decisions without inventing assumptions.

> **Core trust guarantee:** Every `Confirmed` or `Unclear` item must carry a quote verified in code against a single source message (`request` or `reply_1`–`reply_3`). Verification normalizes Unicode NFKC, letter case, collapsed whitespace, curly/straight quotes, and dashes before mapping back to exact original character spans; any model-extracted item whose quote cannot be matched is discarded before anything reaches the user.

---

## Features

- **Side-by-side source review**: Original client wording stays visible with clickable highlights linked bidirectionally to each review card.
- **Confirmed / Unclear / Missing classification**:
  - Explicit details (deliverables, counts, dates, budgets, responsibilities, tech constraints) are marked `Confirmed` with code-verified quotes.
  - Vague terms (`"modern"`, `"quickly"`, `"simple"`, `"ASAP"`, `"etc."`), ambiguous dates (`03/04`), ranges (`5-10 pages`), hedging (`"maybe"`, `"if possible"`, `"we may need"`), and negation cues (`"no login needed"`, `"without payments"`) are marked `Unclear` or flagged for human review — never auto-confirmed.
  - Unsettled core decisions are surfaced as `Missing` (with no quote).
- **Hybrid AI + Rule Engine with automatic fallback** (*Improvement 1*):
  - Deterministic rule engine runs immediately in Stage 1 (`Basic mode`), then optional Google Gemini API (`gemini-3.8-flash`, prompt `v3`, optional `GEMINI_FALLBACK_MODEL`) adds enum-coded refinement in Stage 2 (`AI extraction`), gated by `quote_verifier.py` with emails and phone numbers masked before sending.
  - If `LLM_ENABLED=false`, `GEMINI_API_KEY` is missing, or the API times out / rate-limits / errors, BriefReady keeps the instant rules result cleanly with a status badge (`AI extraction on`, `Basic mode (no AI)`, or `Basic mode (AI unavailable)`).
- **Self-correction handling & superseded items**:
  - Clause-initial correction cues (`wait`, `actually`, `sorry`, `i mean`, `scratch that`, `on second thought`, `correction`, `instead`, `rather`, `no wait`, `ignore that`, `change of plan`, `update:`, `edit:`) mark earlier same-field items as `superseded` (`superseded_by`), excluding them from the draft brief, checklist, readiness score, and conflict list while keeping them visible with a link to the replacement.
- **Conflict detection & `needs_check`**: Detects possible contradictions (single-page vs N pages, page counts vs named pages, competing deadlines, unlimited vs capped revisions, competing platforms, `"website only"` vs `"mobile app"`, negated vs included features). Unresolved conflicting items display as `needs_check` (amber dashed highlights and badge), are excluded from Confirmed brief items until resolved, and show a deduction in Readiness.
- **Spam & scam inquiry detection**: Deterministic offline rules flag payment/overpayment scams (`cashier's check`, `send back the difference`), phishing archive/short-link bait, off-platform Telegram lures, bulk SEO spam, and gibberish—displaying verified verbatim quotes, risk score, and readiness deductions without false-flagging real briefs.
- **Reply-to-update & Scope-change guard (`POST /api/v1/scope-check`)**: Supports up to 3 replies in order (`reply_1`–`reply_3`), enforces message boundaries, shows origin tags (`Request`, `Reply 1`–`3`), resolves vague items without lowering readiness when clarified, displays a before/after diff table + score delta, lets users lock the brief as `approved` with timestamp & browser version history, and classifies follow-up messages as `in_scope`, `new_item`, `changes_existing`, or `unclear` in a comparison table using fixed templates.
- **Red-flag review, Brief document & 3-group Checklist**:
  - **Review Tab**: Title format `{Field}: {status}` without repeating the quote, collapsible Evidence details, clickable Red Flags group & filter chip (`serious` / `warning` / `info`) linked to questions, and wavy red-flag text highlights.
  - **Draft Brief**: Compact document layout (`Draft` + date, completeness summary, Summary, `About the client`, grouped sections, Open items, Red flags) storing empty values (`""`) for unresolved fields while showing `"To be confirmed — Client said '...'"` hints and writing `"To be confirmed"` on copy/export, plus in-place field editing (`edited by you`).
  - **Checklist**: Three explicit groups — `Confirmed` (interactive tick-boxes persisted in browser storage), `To confirm` (high/medium unresolved items with short reasons), and `Watch out for` (red flags with severity) — plus progress indicator (`X of 9 confirmed`) and `Copy checklist`.
  - **Ranked Questions**: Conflicts & corrections first, then red-flag questions (`high` impact) and project-type-tailored questions (`app`, `website`, `logo`, `content`), default top-5 cap (high-impact items never hidden) with `Show N more`, optional browser-only `Client name` & `Your name`, and fixed `Formal email`, `Short chat message`, and `Numbered list` templates.
  - **Readiness & Weighted Quality Score (0–100)**: Transparent rubric across 5 weighted categories (`Requirements clarity 25`, `Deliverables completeness 25`, `Timeline clarity 20`, `Technical specifications 15`, `Responsibilities 15`) strictly from evidence-backed requirements + `"Why this label?"` data popover on every review card.
- **Requirement Traceability System (`Traceability` tab)**: Links every extracted requirement back to its enclosing original client sentence, classification (`Confirmed`, `Unclear`, `Missing`), verified evidence quote, verification & user review status, final brief decision, and click-to-highlight jump in the original request.
- **Intelligent Risk & Priority Detection (`Risk` tab)**: Generates a Project Readiness & Risk Report evaluating project delivery, cost implications, technical dependencies, deadline risks, scope creep, and client misunderstandings into `Critical`, `High`, `Medium`, and `Low` severity cards with 4-part structured explanations.
- **Smart Question Generator 2.0**: Groups open client questions into `Must answer before development`, `Technical clarification`, `Design clarification`, `Business clarification`, and `Optional preferences`, displaying priority, related requirement, reason, potential impact if unanswered, plus in-place editing, removal, per-question copy, and full message preview.
- **Client Approval & Sign-Off System (`Approval` tab)**: Supports `Approve brief (Lock baseline)`, `Request changes`, and `Reject brief` actions with recorded reviewer name, date/time, sequential baseline versions (`v1`, `v2`, ...), historical snapshot inspection, and baseline locking for scope checks (never claiming approval without a recorded action).
- **Advanced Version Comparison & Scope Change Management (`Versions` & `Scope` tabs)**: Compares saved brief versions side-by-side and evaluates later client messages against the locked baseline into `in_scope`, `new_requirement`, `modified_requirement`, `removed_requirement`, and `unclear_change` with exact before/after requirement diff, extracted change reason, deliverable impact, optional estimate suggestions (never stated as confirmed fact), affected tasks, and persistent change history.
- **Multiple Project Workspace (`Dashboard`)**: Isolated multi-project workspace management in browser `localStorage` supporting project cards, creation, editing/renaming, archiving, deletion, and zero cross-project data leakage.
  - **Markdown export (`.md`)** (including version log, field diff, questions, and readiness breakdown) and **Print / Save as PDF** (`@media print`).

---

## Architecture & Input Limits

```text
Browser (React + Vite + TypeScript)
  │  Drafts in browser localStorage only; maxLength synced from GET /health
  ▼
FastAPI Backend (Python)
  ├── 1. schemas.py + normalizer.py — Single-source limits (15,000 request / 10,000 reply),
  │                                   enforced by Pydantic (422) and normalizer; control-char cleanup;
  │                                   language confidence check
  ├── 2. rule_engine.py             — Always-on pattern tables, vague lexicon, clause-scoped negation/hedging, red flags
  ├── 3. llm_adapter.py             — Optional Gemini API (15s timeout, transient retry, fallback model, SHA-256 cache)
  ├── 4. quote_verifier.py          — NFKC, case/whitespace/quote/dash-normalized span verification (code gate)
  ├── 5. conflict_detector.py       — Contradiction detection across fields & synonym concepts
  ├── 6. output_builder.py          — Template-built Brief, Checklist, Questions 2.0, Diff table, 5-parameter Quality Score
  ├── 7. intelligence.py            — Requirement Traceability matrix, Risk & Priority Report, Quality Rubric & Question categorization
  └── 8. scope_checker.py           — Version & follow-up change impact analyzer (in-scope / new / modified / removed / unclear)
```

### Three Major Improvements
1. **Smart Requirement Intelligence (`backend/app/intelligence.py`, `TraceabilityPanel`)**: Assigns unique IDs (`REQ-001`…), links requirements to deliverables and acceptance criteria (`"To be confirmed"` unless verified), flags duplicate claims and contradictory/vague phrasing (`fast`, `modern`, `user-friendly`, `secure`), and summarizes counts across a 6-metric Requirement Traceability Dashboard.
2. **Intelligent Risk & Clarification Engine (`backend/app/intelligence.py`, `RiskAssessmentPanel`)**: Audits 8 project risk areas (budget, deadline, responsibilities, unclear scope, conflicts, technical specs, unclarified dependencies, acceptance criteria), reports severity (`Low`/`Medium`/`High`/`Critical`), evidence quotes, possible impact, recommended action, and context-tied clarification questions grouped into 5 actionable categories.
3. **Scope Change Management & Client Approval (`backend/app/scope_checker.py`, `ScopeChangeManagementPanel`, `ClientApprovalPanel`)**: Compares follow-up messages against approved baselines (`added`, `removed`, `modified`, `unchanged`, `unclear`), flags scope expansion, lists deliverable impact, potential risks, optional estimates, and clarification questions—always marking changes `Pending approval` until explicit client sign-off (supported both per-requirement and at the full-brief baseline level).

### Folder Structure
```text
hackwithpune/
├── backend/
│   ├── app/          # FastAPI routes, schemas, normalizer, rules, Gemini adapter, verifier, intelligence, scope checker
│   ├── tests/        # pytest suite + requests_30 / unseen_10 / corrections_set / followup_20 datasets
│   └── .env.example  # Placeholder config (GEMINI_API_KEY optional)
├── frontend/
│   └── src/          # React 19 + TypeScript + Vite SPA, ProjectDashboard & WorkspacePanels
├── scripts/          # benchmark.py & pw_smoke.mjs (Playwright + Axe E2E)
└── docs/             # Architecture, test metrics, disclosures & usability script
```

### API Endpoints
- `GET /health` — Server status, `llm_configured`, active limits (`15000` / `10000`).
- `POST /api/analyze` — Extracts & verifies requirements, traceability matrix, risk report, questions, draft brief, checklist, spam signals, and 7-factor readiness score.
- `POST /api/recompute` — Recomputes brief, traceability, risk report, questions, and quality score instantaneously after manual review edits.
- `POST /api/v1/scope-check` (alias `/api/scope-check`) — Compares follow-up client messages against confirmed/approved brief baselines with Change Impact Report & clarification questions.

---

## Local Setup

### One-command dev launcher (Recommended)

```powershell
backend\.venv\Scripts\python.exe dev.py
```

Open `http://localhost:5173`.

### Manual setup (two terminals)

1. **Backend (FastAPI)**:
   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   cp .env.example .env
   # Optional: set GEMINI_API_KEY=... in .env (works without it in rules-only mode)
   uvicorn app.main:app --reload --port 8000
   ```
2. **Frontend (React + Vite)**:
   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

### Tests & Benchmarks

```powershell
backend\.venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests -v -s
backend\.venv\Scripts\python.exe scripts\benchmark.py
```

See [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) for the latest per-field precision, recall, confusion tables, and Round 1 plan target measurements across `requests_30.json`, `unseen_10.json`, `corrections_set.json`, and `followup_20.json`.

---

## Deployment (Single-Service Free Tier on Render)

BriefReady deploys as a **single Render Free Web Service** using the root [`Dockerfile`](Dockerfile) and [`render.yaml`](render.yaml):

1. Stage 1 (`node:22-slim`) installs frontend dependencies and builds the React + Vite app with `VITE_API_BASE_URL=""` (same-origin `/api/*` and `/health` calls).
2. Stage 2 (`python:3.12-slim`) installs `backend/requirements.txt`, copies the built SPA into `/app/backend/static`, and starts FastAPI (`uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers`), serving both the UI and API from one Render URL with SPA refresh fallback.
3. **Gemini API Setup in Render Dashboard:** In your Render service → **Environment**, add secret `GEMINI_API_KEY` (leave out of Git). Supported models in [`backend/app/llm_adapter.py`](backend/app/llm_adapter.py) are `GEMINI_MODEL=gemini-3.8-flash` (default) and optional `GEMINI_FALLBACK_MODEL=gemini-2.5-flash`. Wait-free offline rules-only fallback still works if `GEMINI_API_KEY` is omitted.

---

## Documentation & Judge Evidence

| Document | Contents |
| :--- | :--- |
| [`docs/PRESENTATION.md`](docs/PRESENTATION.md) | Concise product presentation & architecture report (problem, users, workflow, impact) |
| [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) | Per-field accuracy, recall, confusion tables, and Round 1 plan target measurements |
| [`docs/DISCLOSURE_AND_SUBMISSION.md`](docs/DISCLOSURE_AND_SUBMISSION.md) | Technical stack, Gemini API / prompt disclosure, 3 improvements, privacy, security & licenses |
| [`docs/UX_TEST_SCRIPT.md`](docs/UX_TEST_SCRIPT.md) | 5-task human usability protocol & Nielsen heuristics audit |

---

## Team & Participant Details

- **Team Name:** HackAgnt
- **Team Size:** 1
- **Participant:** Bapanapalli Lakshmi Narasimha Joshitha
- **Institution:** Vignans foundation for science,technology and research
- **Role:** Product, research, frontend, backend, testing, documentation, and deployment

### Known Limitations & Future Improvements
- **Known Limitations:** Rule patterns and vague lexicons target English (plus common Hinglish/Telugu cues); other languages emit a low-confidence notice. Browser `localStorage` isolates projects per device without multi-user cloud auth.
- **Future Improvements:** Optional cloud PostgreSQL sync with shareable client review magic links, DOCX export alongside Markdown/PDF, and multi-language lexicon packs.
