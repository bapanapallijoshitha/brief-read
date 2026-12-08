# BriefReady — Architecture, Disclosures, Testing & Roadmap

Prepared for Round 2 (The Build) and Round 3 (The Finish) — Team **HackAgnt**.

---

## 1. Participant & Contribution Statement

- **Team Name:** HackAgnt
- **Team Size:** 1 (Solo)
- **Participant Full Name:** Bapanapalli Lakshmi Narasimha Joshitha
- **College / Organisation:** Vignans foundation for science,technology and research
- **Contribution:** 100% — problem research, 30-request hand-labelled set + 10 unseen test requests, FastAPI backend (normalizer, rule engine, Gemini adapter, quote verifier, conflict detector, reply-to-update diffing, readiness scoring), React + Vite TypeScript frontend, accessibility & dark-mode styling, automated pytest & fuzz suite, CI workflow, and documentation.

---

## 2. Technology, API, Model & Library Disclosures

### Backend (`backend/requirements.txt`)
- **Python** (tested on Python 3.14.6; `render.yaml` pins `3.12.8` for Render; CI uses `3.12`)
- **FastAPI** (`>=0.115.0`) & **Uvicorn** (`>=0.32.0`) — HTTP API, OpenAPI validation, CORS, proxy-aware rate limiting (`TRUST_PROXY`), and `/health` endpoint
- **Pydantic** (`>=2.9.0`) — strict typed request/response and LLM JSON schema validation
- **google-genai** (`>=2.30.1`) — official Google GenAI Python SDK (`Interactions` API)
- **python-dotenv** (`>=1.0.1`) — local environment configuration
- **pytest** (`>=8.3.0`) & **httpx** (`>=0.27.0`) — automated unit, benchmark, Unicode fuzz, failure-injection, and API tests

### Frontend (`frontend/package.json`)
- **React** (`^19.0.0`) & **React DOM** (`^19.0.0`)
- **TypeScript** (`^5.6.3`) & **Vite** (`^6.0.0`)
- **@rollup/wasm-node** (configured as a `devDependency` alias `"rollup": "npm:@rollup/wasm-node@4.70.0"` in `frontend/package.json`) — cross-platform WebAssembly Rollup build compatible with strict Windows Application Control environments as well as Linux CI
- **lucide-react** (`^0.468.0`) — open-source SVG icons paired with text labels

### External AI Service, Prompt Version & Fallback Behaviour
- **Provider & Model:** Google Gemini API via `client.interactions.create` (with automatic `client.models.generate_content` safety fallback on Interactions errors/timeouts). Primary/fallback configuration uses `GEMINI_MODEL=gemini-3.6-flash` and `GEMINI_FALLBACK_MODEL=gemini-3.8-flash` (shut-down `gemini-2.5-flash` replaced), `PROMPT_VERSION = "v3"`, `thinking_level = "low"` for Gemini 3.x models, `store = False`, `timeout = 8.0s`.
- **Disable / Offline Switch:** `LLM_ENABLED=false` disables all model calls for deterministic offline runs and demos. When unconfigured on the server, the app shows a calm info banner (`"AI is not set up on this server. Basic mode is used."`) and disables the `"Do not send to AI"` checkbox.
- **Retry & Parameter Resilience:**
  - Transient failures (`timeout`, `rate_limited` 429, 5xx) retry once after a short backoff (`0.35s`). Non-transient failures (`auth` 401/403, `bad_json` / schema errors) never retry.
  - If the target endpoint/model rejects `generation_config` (`temperature`), the adapter retries immediately without it and caches that preference for the process.
  - Every fallback sets a machine-readable `fallback_code` (`no_key`, `disabled`, `timeout`, `rate_limited`, `bad_json`, `auth`, `other`) plus a readable `fallback_reason`, surfaced as an amber warning notice only when an AI call actually fails.
- **Quote Verification, Self-Corrections, Reply Resolution, Scope Check & Question Ranking:**
  - `quote_verifier.py` matches model quotes against a single message (`request` or `reply_1`–`reply_3`, never crossing message boundaries) after Unicode NFKC, case, collapsed whitespace, curly/straight quote, and dash normalization, mapping back to exact original character spans. Model output is schema-restricted to enum `reason_code` values (`prompt_version = "v3"`); model prose never enters briefs, checklists, questions, or explanations.
  - `preprocessor.py` preserves exact character offsets across email quotes (`>` / `On ... wrote:`), forwarded headers, signatures/disclaimers, and WhatsApp exports while tagging speaker turns.
  - Self-correction cues (`wait`, `actually`, `sorry`, `i mean`, `scratch that`, etc.) mark earlier same-field items `superseded` (`superseded_by`), keeping them visible in review while excluding them from the brief, checklist, score, and conflict list. Conflicting items display as `needs_check` until resolved.
  - Reply updates (`reply_1`–`reply_3`) resolve earlier vague items (`resolved_by_reply`) and supersede older values cleanly without lowering readiness when clarified, displaying origin tags, a diff table, follow-up message templates, and inline `"Add the client's answer"` inputs.
  - Scope-change guard (`POST /api/v1/scope-check` with `/api/scope-check` alias) classifies later messages against locked brief items (`in_scope`, `new_item`, `changes_existing`, `unclear`) with deterministic templates.
  - Default question view ranks conflicts and red-flag questions first (`high` impact, never `low`) using project-type templates (`app`, `website`, `logo`, `content`) with default top-5 cap (`Show N more`), optional browser-only `Client name` & `Your name`, and `Formal email`, `Short chat message`, and `Numbered list` formats.
  - User-edited review items submitted to `/api/recompute` are accepted as intentional human overrides. Emails and phone numbers are masked (`redact_pii_for_llm`) before any text is sent to Gemini.
- **Privacy Notice:** Only the pasted request/reply text is sent when `GEMINI_API_KEY` is configured and AI mode is enabled. Users are advised via an on-screen notice not to paste confidential client data.

### AI Assistance Disclosure
- AI coding assistance (Gemini 3.1 / Antigravity) was used inside the workspace to accelerate refactoring, UI redesign, and test authoring; every algorithm, template, verification rule, and test output was inspected and run locally.
- Earlier Round 1 plan editing used Claude as disclosed in the Round 1 plan.

---

## 3. Automated Testing & Benchmark Results

All tests live in `backend/tests/test_briefready.py`, `backend/tests/data/requests_30.json` (30 hand-labelled requests), `backend/tests/data/unseen_10.json` (10 unseen requests), `backend/tests/data/corrections_set.json` (4 self-correction requests), and `backend/tests/data/followup_20.json` (20 follow-up & Round 1 alignment cases). Full per-field precision, recall, confusion tables, and Round 1 plan targets are generated into [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) by `scripts/benchmark.py`.

Latest offline measured run (`pytest -c backend/pytest.ini backend/tests`, no API key):
- **Total test cases:** **44 / 44 passed**
- **Untraceable Confirmed/Unclear items across all datasets (64 requests):** **0**
- **Combined Vague / Missing recall across all 4 datasets:** **118 / 120 (98.3%)** (plan target: >= 90%)
- **30-request set (`requests_30.json`):** **184 / 187 (98.4%)** label accuracy, **74 / 76 (97.4%)** vague/missing recall
- **Unseen 10-request set (`unseen_10.json`):** **58 / 60 (96.7%)** label accuracy, **25 / 25 (100.0%)** vague/missing recall
- **Self-corrections set (`corrections_set.json`):** **11 / 11 (100.0%)** label accuracy, **3 / 3 (100.0%)** superseded recall
- **Follow-up & plan alignment set (`followup_20.json`):** **71 / 71 (100.0%)** label accuracy, **17 / 17 (100.0%)** vague/missing recall, **6 / 6 (100.0%)** superseded recall
- **OpenAPI / TypeScript contract test, property-based Unicode verifier tests, Requirement Traceability / Risk Report / Questions 2.0 / Weighted Quality Score / `removed_requirement` impact tests, scope-check 6-scenario suite (`/api/v1/scope-check`), failure-injection tests, request ID + metrics logging, and Playwright + axe verification** across all 9 tabs (`Questions`, `Review`, `Traceability`, `Brief`, `Risk`, `Approval`, `Versions`, `Scope`, `Checklist`), Dashboard project isolation, themes (`light`, `dark`, `forced-colors`), and viewports (`320–1600px`) all pass offline.

---

## 4. Privacy, Security & Input Limits

- **Length Limits & Enforcement:** `MAX_REQUEST_LENGTH = 15,000` characters and `MAX_REPLY_LENGTH = 10,000` characters are defined once in `backend/app/schemas.py`, enforced at the FastAPI/Pydantic boundary (`HTTP 422`), re-checked in `backend/app/normalizer.py`, exposed via `GET /health`, and mirrored on `<textarea maxLength={...}>` in the React frontend.
- **Privacy by design:** No server-side database or request logging; pasted texts never appear in backend logs (only non-content metrics such as latency, model, and discarded-item counts are logged). Drafts live only in browser `localStorage` with a one-click **Clear all** control.
- **Security controls:** `GEMINI_API_KEY` stays strictly on the backend; proxy-aware sliding-window per-IP rate limiting (60 req/min, stale buckets evicted); explicit CORS allowlist; pasted text is rendered exclusively as React text nodes (never raw HTML); model input is wrapped in explicit data delimiters and validated against a Pydantic schema plus quote verification.
- **Accessibility:** Semantic landmarks (`header`, `main`, `footer`), skip-to-workspace link, accessible `role="tablist"` with keyboard arrow navigation and border-bottom `::after` active indicator (Forced Colors safe), status badges combining icons + uppercase text labels (never color alone), `:focus-visible` outlines, `min-block-size >= 36px` touch targets, `role="status"` clipboard announcements, `prefers-reduced-motion` support, 360px mobile support, and light/dark `color-scheme` theming with manual Auto/Light/Dark override.

---

## 5. User Survey & Usability Sessions (To Be Completed)

- **Freelancer Survey (target 15–30 responses):** *To be completed* — real response count and findings will be recorded here once field collection finishes. No placeholder or fabricated figures are reported.
- **Usability Sessions (target 3–5 testers):** *To be completed* — real session observations and fixes will be recorded here after conducting live walkthroughs.

---

## 6. Known Limitations & Future Roadmap

### Known Limitations
1. **Language coverage:** Patterns and vague-term lexicons are calibrated primarily for English requests (plus common Hindi/Telugu/Hinglish urgency and negation cues); other non-English inputs receive a low-confidence warning.
2. **Free-tier backend cold start:** On free-tier hosting (Render), idle sleep can add 30–60s to the very first request.
3. **Rule-based nuance without LLM:** In offline/rules-only mode, highly idiomatic phrasing outside the rule patterns and lexicon may fall back to `Missing` until edited by the user or extracted via Gemini.
4. **Word `.docx` export:** Intentionally deferred; Markdown (`.md`), plain text Copy, and Print-to-PDF exports are shipped.

### Upgraded Platform Capabilities
1. **Requirement Traceability System:** Enclosing sentence extraction, verified quote link, verification status, user review status, final decision rationale, and click-to-highlight jump (`backend/app/intelligence.py`, `TraceabilityPanel`).
2. **Intelligent Risk & Priority Detection Engine:** Evaluates 6 delivery/cost/dependency/deadline/scope-creep dimensions into `Critical`, `High`, `Medium`, and `Low` risks with 4 structured explanations (`backend/app/intelligence.py`, `RiskAssessmentPanel`).
3. **Smart Question Generator 2.0 & 7-Parameter Quality Rubric:** Groups questions across 5 decision categories with `potential_impact` and computes a weighted 100-point rubric (`20 + 15 + 15 + 15 + 15 + 10 + 10 = 100`) purely from evidence-backed requirements (`backend/app/intelligence.py`, `backend/app/output_builder.py`).
4. **Client Approval, Version Comparison, Change Impact Analysis & Multi-Project Workspaces:** Real recorded client sign-off workflow (`v1, v2...`), `removed_requirement` + optional cost/timeline estimate impact analysis (`backend/app/scope_checker.py`), and strictly isolated project cards in `ProjectDashboard.tsx`.

### Open-Source Licenses & Attribution
- Backend: FastAPI, Pydantic, Uvicorn (MIT/BSD); `google-genai` (Apache-2.0); `pytest`, `httpx` (MIT/BSD).
- Frontend: React, Vite, TypeScript (MIT); `lucide-react` (ISC).

### Future Roadmap
1. Client-facing answer link where clients answer only the open ranked questions directly.
2. Expanded multi-language intake (beyond current Hindi/Telugu/Hinglish cue coverage).
3. Optional workspace templates and team proposal/task tool exports.
