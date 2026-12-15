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
