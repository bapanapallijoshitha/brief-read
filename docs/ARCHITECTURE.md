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
