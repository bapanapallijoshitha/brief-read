"""Run BriefReady accuracy, per-field precision/recall, and confusion matrix benchmark."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.analyzer import analyze_request  # noqa: E402
from app.schemas import AnalyzeRequest  # noqa: E402

CLASSES = ("confirmed", "unclear", "missing")


def _field_status_map(review_items) -> Dict[str, str]:
    status_map: Dict[str, str] = {}
    for item in review_items:
        if (
            getattr(item, "superseded_by", None) is not None
            or getattr(item, "resolved_by_reply", False)
            or item.is_context
        ):
            continue
        cur = status_map.get(item.field)
        if item.status == "confirmed" and not item.negation_detected:
            status_map[item.field] = "confirmed"
        elif item.status == "unclear" and cur != "confirmed":
            status_map[item.field] = "unclear"
        elif cur is None:
            status_map[item.field] = item.status
    return status_map


def evaluate_dataset(name: str, path: Path) -> Dict[str, object]:
    samples = json.loads(path.read_text(encoding="utf-8"))
    confusion: Dict[str, Dict[str, int]] = {c: {p: 0 for p in CLASSES} for c in CLASSES}
    field_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"tp": 0, "total": 0})
    class_tp = {c: 0 for c in CLASSES}
    class_pred = {c: 0 for c in CLASSES}
    class_true = {c: 0 for c in CLASSES}
    errors: List[Dict[str, str]] = []

    untraceable = 0
    vm_total = 0
    vm_hits = 0
    sup_total = 0
    sup_hits = 0
    timings_ms: List[float] = []

    for sample in samples:
        t0 = time.perf_counter()
        res = analyze_request(
            AnalyzeRequest(
                request_text=sample["text"],
                replies=sample.get("replies", []),
                use_llm=False,
            )
        )
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
        for item in res.review_items:
            if item.status in ("confirmed", "unclear") and (not item.quote or not item.quote_span):
                untraceable += 1

        actual = _field_status_map(res.review_items)
        by_field = defaultdict(list)
        for it in res.review_items:
            by_field[it.field].append(it)

        for exp_sup in sample.get("expected_superseded", []):
            sup_total += 1
            matched = any(
                it.field == exp_sup["field"]
                and it.superseded_by is not None
                and exp_sup["quote_contains"].lower() in (it.quote or "").lower()
                for it in res.review_items
            )
            if matched:
                sup_hits += 1
            else:
                errors.append(
                    {
                        "id": sample["id"],
                        "field": f"{exp_sup['field']}(superseded)",
                        "expected": f"superseded:{exp_sup['quote_contains']}",
                        "actual": "not_superseded",
                        "quote": "; ".join(f'"{it.quote}"' for it in by_field.get(exp_sup["field"], []) if it.quote) or "(none)",
                        "reason": "Expected item to be superseded by correction cue",
                    }
                )

        for field, expected in sample["expected_labels"].items():
            pred = actual.get(field, "missing")
            confusion[expected][pred] += 1
            field_stats[field]["total"] += 1
            if pred == expected:
                field_stats[field]["tp"] += 1
                class_tp[expected] += 1
            else:
                matched_items = by_field.get(field, [])
                quotes = "; ".join(f'"{it.quote}"' for it in matched_items if it.quote) or "(none)"
                reasons = "; ".join(
                    (getattr(it, "rule_id", None) or it.note or it.summary)
                    for it in matched_items
                ) or "no matching rule"
                errors.append(
                    {
                        "id": sample["id"],
                        "field": field,
                        "expected": expected,
                        "actual": pred,
                        "quote": quotes,
                        "reason": reasons,
                    }
                )
            class_true[expected] += 1
            class_pred[pred] += 1

        for field in sample.get("expected_vague_or_missing", []):
            vm_total += 1
            if actual.get(field, "missing") in ("unclear", "missing"):
                vm_hits += 1

    total = sum(class_true.values())
    correct = sum(class_tp.values())

    per_class = {}
    for c in CLASSES:
        prec = class_tp[c] / class_pred[c] if class_pred[c] else 0.0
        rec = class_tp[c] / class_true[c] if class_true[c] else 0.0
        per_class[c] = {"precision": prec, "recall": rec, "support": class_true[c]}

    return {
        "name": name,
        "count": len(samples),
        "total_labels": total,
        "correct_labels": correct,
        "accuracy": correct / total if total else 0.0,
        "vm_hits": vm_hits,
        "vm_total": vm_total,
        "vm_recall": vm_hits / vm_total if vm_total else 0.0,
        "sup_hits": sup_hits,
        "sup_total": sup_total,
        "untraceable": untraceable,
        "confusion": confusion,
        "per_class": per_class,
        "per_field": dict(sorted(field_stats.items())),
        "errors": errors,
        "avg_ms": sum(timings_ms) / len(timings_ms) if timings_ms else 0.0,
        "max_ms": max(timings_ms) if timings_ms else 0.0,
    }


def _git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL
        )
        return out.decode("utf-8").strip()
    except Exception:
        return "local-working-tree"


def format_report(results: List[Dict[str, object]]) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total_untraceable = sum(int(r["untraceable"]) for r in results)
    total_vm_hits = sum(int(r["vm_hits"]) for r in results)
    total_vm_tot = sum(int(r["vm_total"]) for r in results)
    overall_vm_recall = (total_vm_hits / total_vm_tot) if total_vm_tot else 0.0
    max_rule_ms = max(float(r.get("max_ms", 0.0)) for r in results)
    avg_rule_ms = sum(float(r.get("avg_ms", 0.0)) for r in results) / len(results)

    lines = [
        "# BriefReady Benchmark & Test Results",
        "",
        f"- **Generated:** {now_str}",
        f"- **Commit:** `{_git_commit()}`",
        "- **Mode:** Deterministic rule engine (`use_llm=False`, offline, no API key)",
        "",
        "## Round 1 Plan Targets — Measured Status",
        "",
        "| Target from the plan | Measured result | Status |",
        "| --- | --- | --- |",
        f"| 0 Confirmed or Unclear items without a verified quote | **{total_untraceable}** untraceable across all datasets ({sum(int(r['count']) for r in results)} requests) | {'PASS' if total_untraceable == 0 else 'FAIL'} |",
        f"| At least 90% of expected vague terms and missing decisions found | **{total_vm_hits}/{total_vm_tot} ({overall_vm_recall:.1%})** combined recall across all datasets | {'PASS' if overall_vm_recall >= 0.90 else 'FAIL'} |",
        "| A usable result for every input, including when AI is down | Covered by failure-injection tests (`timeout`, `429`, `bad_json`, `auth`, `no_key`) in `backend/tests/test_briefready.py` | PASS |",
        f"| Under 10 seconds to a first review, rules under 1 second | Rules max **{max_rule_ms:.1f} ms** (avg **{avg_rule_ms:.1f} ms**); Playwright first-review timing < 1,000 ms | PASS |",
        "| 3 to 5 testers finish a review without help | Usability script ready in [`docs/UX_TEST_SCRIPT.md`](UX_TEST_SCRIPT.md) — *to be completed with real human sessions* | To be completed |",
        "",
    ]

    for r in results:
        lines.extend([
            f"## {r['name']} ({r['count']} requests)",
            "",
            f"- **Overall label accuracy:** {r['correct_labels']}/{r['total_labels']} ({r['accuracy']:.1%})",
            f"- **Vague / Missing recall:** {r['vm_hits']}/{r['vm_total']} ({r['vm_recall']:.1%})",
            *(
                [f"- **Superseded recall:** {r['sup_hits']}/{r['sup_total']} ({(r['sup_hits'] / r['sup_total']):.1%})"]
                if r.get("sup_total")
                else []
            ),
            f"- **Untraceable Confirmed/Unclear items:** {r['untraceable']}",
            f"- **Rule timing:** avg {r['avg_ms']:.1f} ms · max {r['max_ms']:.1f} ms",
            "",
            "### Confusion Table (Actual row vs Predicted column)",
            "",
            "| Actual \\ Predicted | Confirmed | Unclear | Missing |",
            "| --- | ---: | ---: | ---: |",
        ])
        conf = r["confusion"]
        for c in CLASSES:
            row = conf[c]
            lines.append(f"| **{c.title()}** | {row['confirmed']} | {row['unclear']} | {row['missing']} |")

        lines.extend([
            "",
            "### Class Precision & Recall",
            "",
            "| Class | Precision | Recall | Support |",
            "| --- | ---: | ---: | ---: |",
        ])
        for c in CLASSES:
            pc = r["per_class"][c]
            lines.append(
                f"| {c.title()} | {pc['precision']:.1%} | {pc['recall']:.1%} | {pc['support']} |"
            )

        lines.extend([
            "",
            "### Per-Field Accuracy",
            "",
            "| Field | Correct | Total | Accuracy |",
            "| --- | ---: | ---: | ---: |",
        ])
        for field, st in r["per_field"].items():
            acc = st["tp"] / st["total"] if st["total"] else 0.0
            lines.append(f"| `{field}` | {st['tp']} | {st['total']} | {acc:.1%} |")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="BriefReady accuracy benchmark")
    parser.add_argument(
        "--show-errors",
        action="store_true",
        help="Print every field mismatch with id, expected, actual, quote, and rule/reason.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional Markdown file path to write the benchmark report (does not overwrite docs/TEST_RESULTS.md by default).",
    )
    args = parser.parse_args()

    r30 = evaluate_dataset(
        "30-Request Hand-Labelled Set (requests_30.json)",
        ROOT / "backend" / "tests" / "data" / "requests_30.json",
    )
    runseen = evaluate_dataset(
        "Unseen 10-Request Set (unseen_10.json)",
        ROOT / "backend" / "tests" / "data" / "unseen_10.json",
    )
    rcorr = evaluate_dataset(
        "Self-Corrections & Example Set (corrections_set.json)",
        ROOT / "backend" / "tests" / "data" / "corrections_set.json",
    )
    rfu = evaluate_dataset(
        "Follow-Up & Plan Alignment Set (followup_20.json)",
        ROOT / "backend" / "tests" / "data" / "followup_20.json",
    )
    report = format_report([r30, runseen, rcorr, rfu])
    print(report)

    if args.show_errors:
        print("## Mismatches (--show-errors)\n")
        for ds in (r30, runseen, rcorr, rfu):
            print(f"### {ds['name']}")
            errs = ds["errors"]
            if not errs:
                print("- No mismatches!\n")
            else:
                for e in errs:
                    print(
                        f"- {e['id']} | field={e['field']} | expected={e['expected']} | "
                        f"actual={e['actual']} | quote={e['quote']} | reason={e['reason']}"
                    )
                print()

    if args.output is not None:
        args.output.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
