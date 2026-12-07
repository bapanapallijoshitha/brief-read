# BriefReady Benchmark & Test Results

- **Generated:** 2026-12-07 16:59 UTC
- **Commit:** `38c8330`
- **Mode:** Deterministic rule engine (`use_llm=False`, offline, no API key)

## Round 1 Plan Targets — Measured Status

| Target from the plan | Measured result | Status |
| --- | --- | --- |
| 0 Confirmed or Unclear items without a verified quote | **0** untraceable across all datasets (64 requests) | PASS |
| At least 90% of expected vague terms and missing decisions found | **118/120 (98.3%)** combined recall across all datasets | PASS |
| A usable result for every input, including when AI is down | Covered by failure-injection tests (`timeout`, `429`, `bad_json`, `auth`, `no_key`) in `backend/tests/test_briefready.py` | PASS |
| Under 10 seconds to a first review, rules under 1 second | Rules max **29.0 ms** (avg **2.9 ms**); Playwright first-review timing < 1,000 ms | PASS |
| 3 to 5 testers finish a review without help | Usability script ready in [`docs/UX_TEST_SCRIPT.md`](UX_TEST_SCRIPT.md) — *to be completed with real human sessions* | To be completed |

## 30-Request Hand-Labelled Set (requests_30.json) (30 requests)

- **Overall label accuracy:** 184/187 (98.4%)
- **Vague / Missing recall:** 74/76 (97.4%)
- **Untraceable Confirmed/Unclear items:** 0
- **Rule timing:** avg 3.7 ms · max 29.0 ms

### Confusion Table (Actual row vs Predicted column)

| Actual \ Predicted | Confirmed | Unclear | Missing |
| --- | ---: | ---: | ---: |
| **Confirmed** | 111 | 0 | 1 |
| **Unclear** | 2 | 34 | 0 |
| **Missing** | 0 | 0 | 39 |

### Class Precision & Recall

| Class | Precision | Recall | Support |
| --- | ---: | ---: | ---: |
| Confirmed | 98.2% | 99.1% | 112 |
| Unclear | 100.0% | 94.4% | 36 |
| Missing | 97.5% | 100.0% | 39 |

### Per-Field Accuracy

| Field | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| `budget` | 29 | 29 | 100.0% |
| `content_owner` | 14 | 15 | 93.3% |
| `deadline` | 30 | 30 | 100.0% |
| `definition_of_done` | 4 | 4 | 100.0% |
| `features` | 12 | 14 | 85.7% |
| `hosting_or_deployment` | 5 | 5 | 100.0% |
| `integrations` | 3 | 3 | 100.0% |
| `pages_or_scope` | 20 | 20 | 100.0% |
| `platform_or_stack` | 13 | 13 | 100.0% |
| `project_type` | 29 | 29 | 100.0% |
| `revisions` | 11 | 11 | 100.0% |
| `target_audience` | 1 | 1 | 100.0% |
| `visual_style` | 13 | 13 | 100.0% |

## Unseen 10-Request Set (unseen_10.json) (10 requests)

- **Overall label accuracy:** 58/60 (96.7%)
- **Vague / Missing recall:** 25/25 (100.0%)
- **Untraceable Confirmed/Unclear items:** 0
- **Rule timing:** avg 2.9 ms · max 6.0 ms

### Confusion Table (Actual row vs Predicted column)

| Actual \ Predicted | Confirmed | Unclear | Missing |
| --- | ---: | ---: | ---: |
| **Confirmed** | 35 | 2 | 0 |
| **Unclear** | 0 | 10 | 0 |
| **Missing** | 0 | 0 | 13 |

### Class Precision & Recall

| Class | Precision | Recall | Support |
| --- | ---: | ---: | ---: |
| Confirmed | 100.0% | 94.6% | 37 |
| Unclear | 83.3% | 100.0% | 10 |
| Missing | 100.0% | 100.0% | 13 |

### Per-Field Accuracy

| Field | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| `budget` | 10 | 10 | 100.0% |
| `content_owner` | 6 | 6 | 100.0% |
| `deadline` | 9 | 9 | 100.0% |
| `features` | 6 | 6 | 100.0% |
| `hosting_or_deployment` | 2 | 2 | 100.0% |
| `pages_or_scope` | 7 | 7 | 100.0% |
| `platform_or_stack` | 5 | 6 | 83.3% |
| `project_type` | 8 | 9 | 88.9% |
| `revisions` | 2 | 2 | 100.0% |
| `visual_style` | 3 | 3 | 100.0% |

## Self-Corrections & Example Set (corrections_set.json) (4 requests)

- **Overall label accuracy:** 11/11 (100.0%)
- **Vague / Missing recall:** 2/2 (100.0%)
- **Superseded recall:** 3/3 (100.0%)
- **Untraceable Confirmed/Unclear items:** 0
- **Rule timing:** avg 2.3 ms · max 3.4 ms

### Confusion Table (Actual row vs Predicted column)

| Actual \ Predicted | Confirmed | Unclear | Missing |
| --- | ---: | ---: | ---: |
| **Confirmed** | 9 | 0 | 0 |
| **Unclear** | 0 | 1 | 0 |
| **Missing** | 0 | 0 | 1 |

### Class Precision & Recall

| Class | Precision | Recall | Support |
| --- | ---: | ---: | ---: |
| Confirmed | 100.0% | 100.0% | 9 |
| Unclear | 100.0% | 100.0% | 1 |
| Missing | 100.0% | 100.0% | 1 |

### Per-Field Accuracy

| Field | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| `budget` | 1 | 1 | 100.0% |
| `deadline` | 2 | 2 | 100.0% |
| `features` | 1 | 1 | 100.0% |
| `pages_or_scope` | 1 | 1 | 100.0% |
| `platform_or_stack` | 2 | 2 | 100.0% |
| `project_type` | 4 | 4 | 100.0% |

## Follow-Up & Plan Alignment Set (followup_20.json) (20 requests)

- **Overall label accuracy:** 71/71 (100.0%)
- **Vague / Missing recall:** 17/17 (100.0%)
- **Superseded recall:** 6/6 (100.0%)
- **Untraceable Confirmed/Unclear items:** 0
- **Rule timing:** avg 2.8 ms · max 5.0 ms

### Confusion Table (Actual row vs Predicted column)

| Actual \ Predicted | Confirmed | Unclear | Missing |
| --- | ---: | ---: | ---: |
| **Confirmed** | 54 | 0 | 0 |
| **Unclear** | 0 | 11 | 0 |
| **Missing** | 0 | 0 | 6 |

### Class Precision & Recall

| Class | Precision | Recall | Support |
| --- | ---: | ---: | ---: |
| Confirmed | 100.0% | 100.0% | 54 |
| Unclear | 100.0% | 100.0% | 11 |
| Missing | 100.0% | 100.0% | 6 |

### Per-Field Accuracy

| Field | Correct | Total | Accuracy |
| --- | ---: | ---: | ---: |
| `budget` | 6 | 6 | 100.0% |
| `content_owner` | 4 | 4 | 100.0% |
| `deadline` | 12 | 12 | 100.0% |
| `definition_of_done` | 2 | 2 | 100.0% |
| `features` | 6 | 6 | 100.0% |
| `pages_or_scope` | 11 | 11 | 100.0% |
| `platform_or_stack` | 4 | 4 | 100.0% |
| `project_type` | 18 | 18 | 100.0% |
| `revisions` | 5 | 5 | 100.0% |
| `visual_style` | 3 | 3 | 100.0% |
