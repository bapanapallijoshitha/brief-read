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
  - **Readiness Score (0–100)** & **Evidence Panel**: Transparent breakdown + `"Why this label?"` data popover on every review card.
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
  └── 6. output_builder.py          — Template-built Brief, Checklist, Ranked Questions, Diff table, Readiness Score
```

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

## Deployment

- **Backend (Render)**: Configured via [`render.yaml`](render.yaml) (`uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`, `TRUST_PROXY=true`, health check `/health`). Set `GEMINI_API_KEY` (optional) and `ALLOWED_ORIGINS` (your Vercel URL) in Render environment variables.
- **Frontend (Vercel)**: Root directory `frontend`, build command `npm run build`, output directory `dist`, SPA rewrite in [`frontend/vercel.json`](frontend/vercel.json). Set `VITE_API_BASE_URL` to your Render service URL.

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
