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
