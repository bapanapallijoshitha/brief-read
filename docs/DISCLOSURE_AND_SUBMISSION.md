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
