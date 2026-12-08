# BriefReady — Product Presentation & Architecture Report

> **Honest client-request intake for freelancers and small teams.**  
> *Separate confirmed client facts from vague wording, red flags, and missing decisions—every point backed by a code-verified quote.*

---

## 1. The Problem

Freelancers and small agencies receive messy project requests in chat or email, for example:
> *"Create a sleek mobile app like Uber for local pet walkers. Should be easy, cheap rate, unlimited revisions until we're happy, and we'll figure out the rest later."*

Standard AI assistants silently fill in blanks or invent deliverables, budgets, and timelines. When teams quote from assumed scope, projects stall in unpaid rework and scope disputes.

## 2. Target Users & Organisational Setting

- **Primary users:** Solo freelancers, web/mobile developers, UI/UX designers, and 2–5 person studios scoping fixed-bid or milestone work before kickoff.
- **Usage environment:** Fast mobile (`375 px`) and desktop (`1366 px`) triage of incoming emails/chats before sending a quote.

## 3. Solution & Key Differentiator

BriefReady converts one pasted request (plus up to 3 client replies) into an honest, editable intake workspace:

1. **Zero-Hallucination Guarantee:** Every `Confirmed` or `Unclear` item must match a verbatim span in a single source message via `quote_verifier.py` (**0** untraceable items across 64 benchmark requests). Unverified model outputs are discarded automatically.
2. **Offline-First + Multi-Provider AI (`Groq -> Gemini -> Basic`):** Deterministic rules run in **~1–16 ms** with no API key (`Basic mode`), while Groq (`openai/gpt-oss-20b` primary) and Google Gemini (`gemini-3.6-flash` + `gemini-3.8-flash` secondary fallback) handle unstructured wording with code-verified quotes when configured. Model prose never enters Briefs, Checklists, or Questions.
3. **End-to-End Scope Protection:** Surfaces `Red flags` (`"unlimited revisions"`, `"like Uber"`), **Spam & scam inquiry detection**, self-corrections (`superseded_by`), contradictions (`needs_check`), action-driven 3-group Checklist, Draft Brief storing empty values (`""`) until confirmed, project-type ranked Questions, Reply Diff (`+score delta`), and `POST /api/v1/scope-check`.

---

## 4. End-to-End Workflow (4 Steps)

```text
[1. Paste]  ──▶  [2. Review & Red Flags]  ──▶  [3. Send Ranked Questions]  ──▶  [4. Add Client Reply & Lock]
  Request          Confirmed / Unclear /          Conflicts & Red Flags            Resolves vague terms cleanly,
  + Highlights     Missing + Spam Check           first; 1-click Copy              tracks Diff, checks later scope
```

1. **Paste:** Drop an email/chat draft (browser `localStorage` only; zero server database/logging).
2. **Review:** Click highlighted quotes bidirectionally between original text and review cards (`{Field}: {status}`), inspect `"Why this label?"`, and review Red Flags & Spam alerts.
3. **Questions:** Copy top prioritised, project-type-tailored questions (`Formal email`, `Short chat message`, or `Numbered list`) with optional browser-only `Client name` & `Your name`.
4. **Brief, Checklist & Scope Check:** Edit confirmed Brief fields in place (`edited by you`), tick `Confirmed` checklist items alongside `To confirm` and `Watch out for`, lock the approved brief, and run `POST /api/v1/scope-check` on mid-project requests.

---

## 5. Technology & Architecture

- **Frontend:** React 19 + TypeScript + Vite 6 + accessible custom UI system (`lucide-react` icons, light/dark/forced-colors contrast, `320–1600 px` responsive, `CLS: 0.0323`).
- **Backend & Single-Service Deploy:** FastAPI + Pydantic v2 (`MAX_REQUEST_LENGTH=15,000`, `MAX_REPLY_LENGTH=10,000`, proxy-aware rate limiting, PII masking before LLM calls, deterministic rules, traceability, risk & scope engines) deployed with built React SPA inside one Docker container on Render Free Tier (`https://briefready-jmpz.onrender.com/`).
- **CI & Verification:** GitHub Actions (`.github/workflows/ci.yml`) running `pytest`, `npm run build`, and headless Chromium Playwright + `@axe-core/playwright`.

---

## 6. Measured Evidence & Impact

| Metric | Result | Reference |
| :--- | :--- | :--- |
| Automated pytest suite (offline + mocked Groq/Gemini) | **48 / 48 passed** | [`backend/tests/test_briefready.py`](../backend/tests/test_briefready.py) |
| Label accuracy (`requests_30` / `unseen_10`) | **98.4%** / **96.7%** | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Self-corrections & follow-up alignment sets | **100.0%** (`corrections_set` & `followup_20`) | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Combined vague/missing recall (64 requests) | **118 / 120 (98.3%)** (target: ≥ 90%) | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Untraceable Confirmed/Unclear quotes | **0** | [`docs/TEST_RESULTS.md`](TEST_RESULTS.md) |
| Single-service browser timing, FCP/LCP & CLS | **~185 ms** result · **FCP/LCP 392 ms** · **CLS 0.00–0.03** | [`scripts/pw_smoke.mjs`](../scripts/pw_smoke.mjs) |
| Accessibility (Axe Light / Dark / Forced Colors) | **0 violations** (`320–1366 px`) | [`scripts/pw_smoke.mjs`](../scripts/pw_smoke.mjs) |
| Live moderated human usability sessions | *To be completed* (3–5 participant protocol ready) | [`docs/UX_TEST_SCRIPT.md`](UX_TEST_SCRIPT.md) |
