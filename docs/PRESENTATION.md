# BriefReady — Product Presentation & Architecture Report

> **Honest client-request intake, risk detection, and scope-change tracking for freelancers and small teams.**  
> *Separate confirmed client facts from assumptions, vague wording, conflicts, and missing decisions—every point backed by a code-verified quote.*

---

## 1. The Problem

Freelancers and small agencies receive messy project requests in chat or email, for example:
> *"Create a sleek mobile app like Uber for local pet walkers. Should be easy, cheap rate, unlimited revisions until we're happy, and we'll figure out the rest later."*

Standard AI assistants silently fill in blanks or invent deliverables, budgets, and timelines. When teams quote from assumed scope, projects stall in unpaid rework and scope disputes.

## 2. Target Users & Organisational Setting

- **Primary users:** Solo freelancers, web/mobile developers, UI/UX designers, and 2–5 person studios scoping fixed-bid or milestone work and managing mid-project scope requests.
- **Usage environment:** Fast mobile (`360 px`) and desktop (`1280 px`) triage of incoming emails/chats before quoting and during delivery.

## 3. Solution & Key Differentiators

1. **Code-Verified Quote Guarantee:** Every `Confirmed` or `Unclear` item must match a verbatim span in a single source message via `quote_verifier.py` (**0** untraceable items across 64 benchmark requests). Model `verified` flags are ignored; unverified model quotes are downgraded to `Assumption` (`quote not verified`) with the fake quote hidden from Brief and DOM, and fuzzy matches never become `Confirmed`.
2. **Offline-First + Bounded AI Chain (`Groq -> Gemini -> Basic`):** Deterministic rules run in **~1–15 ms** with no API key (`Basic mode: lower accuracy`). When AI keys are configured, Groq (`openai/gpt-oss-20b` primary) and Google Gemini (`gemini-3.6-flash` + `gemini-3.8-flash` secondary fallback) run within a **20-second** total budget with 1 retry on bad JSON.
3. **Risk & Scope Protection:** Surfaces `Critical`/`High`/`Medium`/`Low` risks (Medium/Low collapsed by default), side-by-side conflicts (`Statement A` vs `Statement B`), 4-state revision policy, High-first ranked questions, Project Readiness (`0–100` with disclaimer), and Scope Change Management (`Adds to the original` vs `Replaces the full scope`, `Pending`/`Approved`/`Rejected` decisions updating the working Brief).

---

## 4. End-to-End Workflow (3 Steps)

```text
[1. Analyse]  ──▶  [2. Clarify]  ──▶  [3. Track changes]
  Paste message      High-first         Compare follow-up replies,
  & inspect quotes   questions &        approve/reject scope changes,
  + risks            risk review        export JSON / .md / Print-to-PDF
```

1. **Analyse:** Paste a client request (or pick one of 6 one-click samples), review verified quotes, `Assumption` flags, and normalized budgets/dates (`date not resolved` for unanchored relative dates).
2. **Clarify:** Inspect collapsed/expanded risks, side-by-side conflicts, and copy High-first prioritised questions (`Formal email`, `Short chat message`, or `Numbered list`).
3. **Track changes:** Lock an approved baseline (`v1`), check later replies (`Adds to the original` or `Replaces the full scope`), approve or reject changes with `"estimate"` impact notes, and export JSON backups, Markdown, or Print-to-PDF.

---

## 5. Technology & Architecture

- **Frontend:** React 19 + TypeScript + Vite 6 + accessible custom UI primitives (`lucide-react` icons, system light/dark via `prefers-color-scheme` + manual override, `360–1280 px` zero horizontal overflow).
- **Backend & Single-Service Deploy:** FastAPI + Pydantic v2 (`MAX_REQUEST_LENGTH=15,000`, `MAX_REPLY_LENGTH=10,000`, CSP & security headers, proxy-aware rate limiting, PII masking before AI calls) deployed with built React SPA inside one Docker container on Render Free Tier (`https://briefready-jmpz.onrender.com/`).

---

## 6. Measured Evidence

| Metric | Result | Reference |
| :--- | :--- | :--- |
| Backend pytest suite (offline + mocked Groq/Gemini + multilingual) | **79 / 79 passed** | [`backend/tests/test_briefready.py`](../backend/tests/test_briefready.py) |
| Frontend unit tests (storage, export/import, approvals, scope, Markdown) | **14 / 14 passed** | [`tests/frontend/run_unit_tests.mjs`](../tests/frontend/run_unit_tests.mjs) |
| Headless Chrome CDP verification suites (Stages 0–6) | **6 / 6 suites passed (12 / 12 reliability checks)** | [`tests/browser/`](../tests/browser/) |
| Label accuracy (`requests_30` / `unseen_10`) | **98.9%** (`185/187`) / **96.7%** (`58/60`) | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Combined vague/missing recall (64 requests) | **118 / 120 (98.3%)** | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Untraceable Confirmed/Unclear quotes | **0** | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Render live deployment check (for `f86feda`) | *Not verified (local `f86feda` unpushed above `origin/main` `d19a8d0`)* | [`docs/DISCLOSURE_AND_SUBMISSION.md`](DISCLOSURE_AND_SUBMISSION.md) |
| Live moderated human usability sessions | *Not verified (pending 3–5 human sessions)* | [`docs/UX_TEST_SCRIPT.md`](UX_TEST_SCRIPT.md) |
