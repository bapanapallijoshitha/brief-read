from __future__ import annotations

import logging
import re
import time
from typing import Dict, List, Optional, Tuple
from .conflict_detector import detect_conflicts
from .intelligence import build_risk_report, build_traceability
from .lexicon import CORE_FIELDS_ORDER, FIELD_META
from .llm_adapter import (
    PROMPT_VERSION,
    REQUEST_ID_CTX,
    TOTAL_LLM_BUDGET_SECONDS,
    extract_with_gemini,
    extract_with_groq,
    sanitize_error_text,
)
from .normalizer import (
    detect_language_notice,
    normalize_currency_info,
    normalize_date_info,
    normalize_optional_text,
    normalize_text,
)
from .output_builder import (
    build_brief,
    build_checklist,
    build_question_templates,
    build_questions,
    build_reply_diff,
    compute_readiness_score,
)
from .quote_verifier import verify_quote, verify_quote_with_match_type
from .rule_engine import detect_spam_signals, run_rule_engine
from .schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ConflictItem,
    EvidenceSummary,
    FieldName,
    ItemStatus,
    QuoteSource,
    QuoteSpan,
    ReasonCode,
    RecomputeRequest,
    ReplyDiffRow,
    ReplySummaryStats,
        ReviewItem,
    ProviderName,
    VerificationStats,
)

_REASON_TEMPLATES: Dict[ReasonCode, str] = {
    "explicit": "Explicit requirement or decision stated by the client.",
    "vague_term": "Vague or subjective wording without measurable criteria — clarify exact requirement.",
    "hedged": "Tentative or conditional wording — confirm whether required in v1.",
    "negated": "Negation or exclusion cue detected — verify whether out of scope.",
    "missing_value": "Mentioned without a specific figure, scope, or date.",
    "reference_only": "Reference site or comparison mentioned — clarify which features are needed.",
    "context_only": "Background client context only — not treated as a deliverable requirement.",
    "disagreement": "Rule engine and model disagreed on status — flagged for human check.",
}


def _template_summary_and_note(
    field: FieldName,
    status: ItemStatus,
    quote: str,
    reason_code: ReasonCode,
    cue_word: Optional[str] = None,
) -> Tuple[str, str]:
    """Generate deterministic summary and explanation text purely from code templates (no model prose)."""
    meta = FIELD_META[field]
    if reason_code == "negated":
        summary = f"{meta.label}: excluded"
    elif reason_code == "hedged":
        summary = f"{meta.label}: hedged"
    elif reason_code == "reference_only":
        summary = f"{meta.label}: reference comparison"
    elif reason_code == "context_only":
        summary = f"{meta.label}: background"
    elif status == "unclear":
        summary = f"{meta.label}: vague"
    else:
        summary = f"{meta.label}: confirmed"

    base_reason = _REASON_TEMPLATES.get(reason_code, "Extracted from client wording.")
    if cue_word:
        note = f"Cue '{cue_word}' detected. {base_reason}"
    else:
        note = base_reason
    return summary, note


def _spans_overlap(a: Optional[QuoteSpan], b: Optional[QuoteSpan]) -> bool:
    if not a or not b or a.source != b.source:
        return False
    return not (a.end <= b.start or b.end <= a.start)


_FEATURE_OVERRIDE_RE = re.compile(
    r"\b(?:online\s+payment|payments?|checkout|shopping\s+cart|cart|booking|appointment|login|sign[- ]?up|mobile\s+support|admin\s+dashboard|2fa|mfa|oauth|sso|https|ssl|gdpr|hipaa|encryption)\b",
    re.IGNORECASE,
)
_PERF_OVERRIDE_RE = re.compile(
    r"\b(?:(?:very|super|really|extremely|ultra)\s+fast|fast\s+(?:loading|load\s+times?|performance|speed|response)|(?:many|lots\s+of|concurrent)\s+users?|high\s+(?:traffic|concurrency|load|scalability)|scalable|scalability|low\s+latency)\b",
    re.IGNORECASE,
)
_A11Y_OVERRIDE_RE = re.compile(
    r"\b(?:wcag|ada\s+complian|screen[- ]reader|keyboard\s+navigation|accessibility|a11y)\b",
    re.IGNORECASE,
)
_ASSET_OVERRIDE_RE = re.compile(
    r"\b(?:client[- ]provided|client[- ]supplied|we\s+will\s+(?:provide|supply|send)|clinic\s+will\s+(?:provide|supply|send)|provided\s+by\s+(?:client|us|me|the\s+client))\b",
    re.IGNORECASE,
)


def _coerce_llm_misclassified_field(quote: str, field: FieldName, category: Category) -> Tuple[FieldName, Category]:
    """Prevent common LLM field misclassifications across features, performance, accessibility, and ownership."""
    if field in ("project_type", "visual_style") and _ASSET_OVERRIDE_RE.search(quote):
        return "content_owner", "responsibility"
    if field == "visual_style" and _FEATURE_OVERRIDE_RE.search(quote):
        return "features", "feature"
    if field in ("deadline", "features", "pages_or_scope", "visual_style") and (
        _PERF_OVERRIDE_RE.search(quote) or _A11Y_OVERRIDE_RE.search(quote)
    ):
        return "definition_of_done", "constraint"
    return field, category


def _merge_rule_and_llm_items(
    rule_items: List[ReviewItem],
    llm_verified: List[ReviewItem],
) -> List[ReviewItem]:
    """Combine deterministic rule items and quote-verified LLM items, flagging disagreements."""
    merged: List[ReviewItem] = [it.model_copy() for it in rule_items]

    for llm_it in llm_verified:
        matched_idx: Optional[int] = None
        for idx, existing in enumerate(merged):
            if existing.field == llm_it.field and _spans_overlap(existing.quote_span, llm_it.quote_span):
                matched_idx = idx
                break

        if matched_idx is not None:
            existing = merged[matched_idx]
            existing.detected_by = "both"
            existing.source = "both"
            if existing.superseded_by is not None or existing.resolved_by_reply:
                continue
            if existing.status == llm_it.status:
                existing.confidence = (
                    "check"
                    if (existing.negation_detected or existing.reason_code in ("negated", "hedged"))
                    else "high"
                )
            elif existing.reason_code in ("hedged", "negated"):
                # Never allow LLM to override explicit deterministic uncertainty or exclusion into Confirmed
                rule_status = existing.status
                existing.disagreement = True
                existing.needs_user_check = True
                existing.status = "unclear"
                existing.confidence = "check"
                extra = f" Rules detected {existing.reason_code}; model said {llm_it.status}."
                existing.note = f"{existing.note or ''}{extra}".strip()
            else:
                # Rule engine and LLM disagree on confirmed vs unclear — flag for human review (no model prose)
                rule_status = existing.status
                existing.disagreement = True
                existing.needs_user_check = True
                existing.status = "unclear"
                existing.confidence = "check"
                existing.reason_code = "disagreement"
                extra = f" Rules said {rule_status}; model said {llm_it.status}."
                existing.note = f"{existing.note or ''}{extra}".strip()
        else:
            # Never resurrect retracted/superseded clauses or invent project deliverables from background context
            overlaps_superseded_or_context = any(
                (existing.superseded_by is not None or existing.resolved_by_reply or existing.is_context)
                and _spans_overlap(existing.quote_span, llm_it.quote_span)
                for existing in merged
            )
            if overlaps_superseded_or_context:
                continue
            # Suppress misclassified LLM overlap when a specific deterministic rule owns that span
            conflicting_rule_owner = any(
                existing.field != llm_it.field
                and existing.category != "context"
                and not existing.is_context
                and _spans_overlap(existing.quote_span, llm_it.quote_span)
                and (
                    (existing.field == "features" and llm_it.field == "visual_style")
                    or (existing.field == "definition_of_done" and llm_it.field in ("deadline", "features"))
                    or (existing.field == "content_owner" and llm_it.field in ("project_type", "visual_style"))
                )
                for existing in merged
            )
            if conflicting_rule_owner:
                continue
            merged.append(llm_it)

    return merged


def _append_missing_core_decisions(items: List[ReviewItem]) -> List[ReviewItem]:
    present_fields = {it.field for it in items}
    result = list(items)
    for field_name in CORE_FIELDS_ORDER:
        if field_name not in present_fields:
            meta = FIELD_META[field_name]
            result.append(
                ReviewItem(
                    id=f"missing-{field_name}",
                    category=meta.category,
                    field=field_name,
                    field_label=meta.label,
                    status="missing",
                    summary=f"Not stated: {meta.label}",
                    quote=None,
                    quote_span=None,
                    detected_by="rules",
                    note=meta.missing_reason,
                    rule_id="RULE_MISSING_CORE",
                    reason_code="missing_value",
                    source="rules",
                    confidence="medium",
                )
            )
    return result


def _best_field_status(items: List[ReviewItem]) -> Dict[FieldName, ItemStatus]:
    best: Dict[FieldName, ItemStatus] = {}
    for it in items:
        if (
            it.is_context
            or it.category == "context"
            or it.superseded_by is not None
            or it.resolved_by_reply
        ):
            continue
        cur = best.get(it.field)
        if it.status == "confirmed" and not it.negation_detected:
            best[it.field] = "confirmed"
        elif it.status == "unclear" and cur != "confirmed":
            best[it.field] = "unclear"
        elif it.status == "assumption" and cur not in ("confirmed", "unclear"):
            best[it.field] = "assumption"
        elif cur is None:
            best[it.field] = it.status
    return best


def _preserve_stable_item_ids(
    items: List[ReviewItem],
    prev_items: List[ReviewItem],
) -> None:
    """Keep existing item IDs stable across edits/replies; only newly added items receive new IDs."""
    used_ids: set[str] = {it.id for it in items}
    id_remap: Dict[str, str] = {}
    prev_by_sig: Dict[Tuple[str, Optional[str], str], str] = {}
    prev_missing_by_field: Dict[str, str] = {}

    for pit in prev_items:
        if pit.status == "missing" and pit.id.startswith("missing-"):
            prev_missing_by_field[pit.field] = pit.id
        elif pit.quote_span and pit.quote:
            sig = (pit.field, pit.quote_span.source, pit.quote.strip().lower())
            prev_by_sig.setdefault(sig, pit.id)

    for it in items:
        old_id = it.id
        if it.quote_span and it.quote:
            sig = (it.field, it.quote_span.source, it.quote.strip().lower())
            target_id = prev_by_sig.get(sig)
            if target_id and target_id != old_id and target_id not in used_ids:
                used_ids.discard(old_id)
                used_ids.add(target_id)
                it.id = target_id
                id_remap[old_id] = target_id
                continue
        if (
            it.quote_span
            and it.quote_span.source != "request"
            and it.field in prev_missing_by_field
        ):
            target_id = prev_missing_by_field[it.field]
            if target_id not in used_ids:
                used_ids.discard(old_id)
                used_ids.add(target_id)
                it.id = target_id
                id_remap[old_id] = target_id

    if id_remap:
        for it in items:
            if it.superseded_by in id_remap:
                it.superseded_by = id_remap[it.superseded_by]
            if it.resolved_by_item_id in id_remap:
                it.resolved_by_item_id = id_remap[it.resolved_by_item_id]


logger = logging.getLogger(__name__)


def _apply_display_statuses(items: List[ReviewItem], conflicts: List[ConflictItem]) -> None:
    """Set display_status ('needs_check' for active conflicts, 'superseded', 'resolved_by_reply', else status)."""
    for it in items:
        it.conflict_reason = None
        if it.superseded_by is not None:
            it.display_status = "superseded"
            it.needs_user_check = False
            continue
        if it.resolved_by_reply:
            it.display_status = "resolved_by_reply"
            it.needs_user_check = False
            continue

        matched_conflict = None
        for c in conflicts:
            if it.field != c.field or not it.quote_span:
                continue
            if _spans_overlap(it.quote_span, c.span_a) or _spans_overlap(it.quote_span, c.span_b):
                matched_conflict = c
                break

        if matched_conflict is not None:
            it.display_status = "needs_check"
            it.needs_user_check = True
            it.conflict_reason = matched_conflict.summary
        elif it.disagreement:
            it.display_status = "needs_check"
            it.needs_user_check = True
        else:
            it.display_status = it.status
            if it.status == "confirmed" and not it.negation_detected and it.reason_code not in ("hedged", "negated"):
                it.needs_user_check = False


def _apply_reply_diff(
    new_items: List[ReviewItem],
    prev_items: List[ReviewItem],
) -> Tuple[List[ReviewItem], str, int, int, int]:
    """Compare new items against previous analysis, tag change_type, and return (items, summary, resolved, changed, new_unclear)."""
    prev_status = _best_field_status(prev_items)
    prev_quotes = {
        (it.field, (it.quote or "").strip().lower())
        for it in prev_items
        if it.quote
    }

    resolved_count = 0
    new_unclear_count = 0
    changed_count = 0

    tagged: List[ReviewItem] = []
    for it in new_items:
        copy_it = it.model_copy()
        p_st = prev_status.get(it.field, "missing")
        is_from_reply = bool(it.quote_span and it.quote_span.source != "request")
        q_key = (it.field, (it.quote or "").strip().lower())

        if is_from_reply and not copy_it.superseded_by and not copy_it.resolved_by_reply:
            copy_it.previous_status = copy_it.previous_status or p_st
            if p_st in ("missing", "unclear", "assumption") and copy_it.status == "confirmed":
                copy_it.change_type = "resolved"
                resolved_count += 1
            elif copy_it.change_type == "updated" or (
                p_st == "confirmed" and copy_it.status == "confirmed" and q_key not in prev_quotes
            ):
                copy_it.change_type = "updated"
                changed_count += 1
            elif copy_it.status == "unclear" and q_key not in prev_quotes:
                copy_it.change_type = "clarified"
                new_unclear_count += 1
            else:
                copy_it.change_type = copy_it.change_type or "unchanged"
        elif not copy_it.change_type:
            copy_it.change_type = "unchanged"
        tagged.append(copy_it)

    if resolved_count == 0 and changed_count == 0 and new_unclear_count == 0:
        summary = "No new details found in this reply"
    else:
        parts = []
        if resolved_count:
            parts.append(f"resolved {resolved_count}")
        if changed_count:
            parts.append(f"changed {changed_count}")
        if new_unclear_count:
            parts.append(f"new unclear {new_unclear_count}")
        summary = ", ".join(parts).capitalize()
    return tagged, summary, resolved_count, changed_count, new_unclear_count


def analyze_request(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Run the full 6-step BriefReady analysis pipeline."""
    started = time.monotonic()
    norm_request = normalize_text(payload.request_text)
    if not norm_request:
        raise ValueError("Please paste a client request to analyse.")
    norm_reply = normalize_optional_text(payload.reply_text)
    norm_replies: List[str] = []
    for raw_r in payload.replies[:3]:
        cleaned_r = normalize_optional_text(raw_r)
        if cleaned_r:
            norm_replies.append(cleaned_r)

    named_replies: List[Tuple[QuoteSource, str]] = []
    if norm_replies:
        reply_sources: List[QuoteSource] = ["reply_1", "reply_2", "reply_3"]
        for idx, r_txt in enumerate(norm_replies):
            named_replies.append((reply_sources[idx], r_txt))
        if not norm_reply:
            norm_reply = norm_replies[-1]
    elif norm_reply:
        named_replies.append(("reply", norm_reply))

    combined_parts = [norm_request] + [txt for _, txt in named_replies]
    language_notice = detect_language_notice("\n".join(combined_parts))

    # Step 2a: Always run deterministic rule engine + spam detector
    rule_items, red_flags = run_rule_engine(
        norm_request,
        reply_text=norm_reply if not norm_replies else None,
        named_replies=named_replies if norm_replies else None,
    )
    spam_report = detect_spam_signals(
        norm_request,
        reply_text=norm_reply if not norm_replies else None,
        named_replies=named_replies if norm_replies else None,
    )

    # Step 2b + Step 3: Provider chain (Groq primary -> Gemini secondary -> Basic fallback)
    verification = VerificationStats(analysis_mode="rules_only", provider="basic")
    verified_llm_items: List[ReviewItem] = []

    if payload.use_llm:
        verification.llm_attempted = True
        attempted_providers: List[str] = []
        rid = REQUEST_ID_CTX.get()
        try:
            ai_deadline = time.monotonic() + TOTAL_LLM_BUDGET_SECONDS

            def _call_provider(fn):
                try:
                    if norm_replies:
                        return fn(norm_request, None, replies_list=norm_replies, deadline_monotonic=ai_deadline)
                    return fn(norm_request, norm_reply, deadline_monotonic=ai_deadline)
                except TypeError:
                    if norm_replies:
                        return fn(norm_request, None, replies_list=norm_replies)
                    return fn(norm_request, norm_reply)

            raw_llm_items, succeeded, groq_model, groq_reason, groq_code = _call_provider(extract_with_groq)
            if groq_code not in ("no_key", "disabled"):
                attempted_providers.append("groq")

            used_provider: ProviderName = "basic"
            used_model: Optional[str] = groq_model
            fallback_used = False
            fallback_reason = groq_reason
            fallback_code = groq_code

            if succeeded:
                used_provider = "groq"
                fallback_used = False
                fallback_reason = None
                fallback_code = None
            else:
                if "groq" in attempted_providers:
                    logger.info(
                        "Groq failed request_id=%s code=%s; attempting Gemini fallback",
                        rid,
                        groq_code,
                    )
                gem_items, gem_ok, gem_model, gem_reason, gem_code = _call_provider(extract_with_gemini)
                if gem_code not in ("no_key", "disabled"):
                    attempted_providers.append("gemini")

                if gem_ok:
                    raw_llm_items = gem_items
                    succeeded = True
                    used_provider = "gemini"
                    used_model = gem_model
                    fallback_used = "groq" in attempted_providers
                    fallback_reason = (
                        f"Primary provider Groq failed ({groq_code}); Gemini fallback succeeded."
                        if fallback_used
                        else None
                    )
                    fallback_code = None
                elif "groq" in attempted_providers and gem_code == "no_key":
                    used_provider = "basic"
                    used_model = groq_model
                    fallback_used = True
                    fallback_code = groq_code
                    fallback_reason = f"{groq_reason} (Gemini fallback key not configured.)"
                elif gem_code not in ("no_key", "disabled"):
                    used_provider = "basic"
                    used_model = gem_model or groq_model
                    fallback_used = True
                    fallback_code = gem_code
                    if "groq" in attempted_providers and groq_reason:
                        fallback_reason = f"{gem_reason} | Primary: {groq_reason}"
                    else:
                        fallback_reason = gem_reason
                elif gem_code == "disabled":
                    used_provider = "basic"
                    used_model = None
                    fallback_used = False
                    fallback_code = "disabled"
                    fallback_reason = gem_reason
                else:
                    used_provider = "basic"
                    used_model = None
                    fallback_used = False
                    fallback_code = "no_key"
                    fallback_reason = "no_key: No AI API key configured (GROQ_API_KEY / GEMINI_API_KEY); using Basic mode."

            verification.provider = used_provider
            verification.model_name = used_model
            verification.llm_succeeded = succeeded
            verification.fallback_used = fallback_used
            verification.attempted_providers = attempted_providers
            verification.fallback_reason = fallback_reason
            verification.fallback_code = fallback_code

            if succeeded:
                verification.analysis_mode = "hybrid"
                verification.llm_raw_items = len(raw_llm_items)
                used_ranges = set()
                named_sources: List[Tuple[QuoteSource, str]] = list(reversed(named_replies)) + [
                    ("request", norm_request)
                ]
                for idx, raw_it in enumerate(raw_llm_items, start=1):
                    span, match_type = verify_quote_with_match_type(
                        raw_it.quote,
                        norm_request,
                        norm_reply,
                        used_ranges=used_ranges,
                        named_sources=named_sources,
                    )
                    meta = FIELD_META[raw_it.field]
                    rc: ReasonCode = getattr(raw_it, "reason_code", None) or (
                        "explicit" if raw_it.status == "confirmed" else "vague_term"
                    )
                    cue = getattr(raw_it, "cue_word", None)
                    if span is None or match_type == "none":
                        verification.llm_dropped_unverified += 1
                        verification.dropped_quotes.append(raw_it.quote)
                        verified_llm_items.append(
                            ReviewItem(
                                id=f"llm-{idx}",
                                category=raw_it.category,
                                field=raw_it.field,
                                field_label=meta.label,
                                status="assumption",
                                display_status="assumption",
                                summary=f"{meta.label}: assumption (quote not verified)",
                                quote=None,
                                quote_span=None,
                                quote_verified=False,
                                quote_flag="quote not verified",
                                detected_by="llm",
                                source="model",
                                reason_code="missing_value",
                                cue_word=cue,
                                confidence="check",
                                negation_detected=False,
                                needs_user_check=True,
                                note=(
                                    "Quote not verified in original message — downgraded to Assumption "
                                    "and withheld from Brief until confirmed with client."
                                ),
                            )
                        )
                        continue
                    used_ranges.add((span.source, span.start, span.end))

                    norm_val: Optional[float] = None
                    norm_unit: Optional[str] = None
                    norm_disp: Optional[str] = None
                    if raw_it.field == "budget":
                        norm_val, norm_unit, norm_disp = normalize_currency_info(span.text)
                    elif raw_it.field == "deadline":
                        norm_val, norm_unit, norm_disp = normalize_date_info(span.text)

                    if match_type == "fuzzy":
                        # Fuzzy match only locates a candidate phrase for review — NEVER mark Confirmed.
                        verification.llm_dropped_unverified += 1
                        verified_llm_items.append(
                            ReviewItem(
                                id=f"llm-{idx}",
                                category=raw_it.category,
                                field=raw_it.field,
                                field_label=meta.label,
                                status="unclear",
                                display_status="unclear",
                                summary=f"{meta.label}: possible match (review quote)",
                                quote=span.text,
                                quote_span=span,
                                quote_verified=False,
                                quote_flag="quote not verified",
                                detected_by="llm",
                                source="model",
                                reason_code="vague_term",
                                cue_word=cue,
                                confidence="check",
                                negation_detected=False,
                                needs_user_check=True,
                                normalized_value=norm_val,
                                normalized_unit=norm_unit,
                                normalized_display=norm_disp,
                                note=(
                                    "Fuzzy match located a candidate span for review only; "
                                    "quote not verified verbatim so never auto-confirmed."
                                ),
                            )
                        )
                        continue

                    eff_field, eff_cat = _coerce_llm_misclassified_field(span.text, raw_it.field, raw_it.category)
                    eff_meta = FIELD_META[eff_field]
                    tpl_summary, tpl_note = _template_summary_and_note(
                        eff_field, raw_it.status, span.text, rc, cue
                    )
                    verified_llm_items.append(
                        ReviewItem(
                            id=f"llm-{idx}",
                            category=eff_cat,
                            field=eff_field,
                            field_label=eff_meta.label,
                            status=raw_it.status,
                            summary=tpl_summary,
                            quote=span.text,
                            quote_span=span,
                            quote_verified=True,
                            detected_by="llm",
                            source="model",
                            reason_code=rc,
                            cue_word=cue,
                            confidence="check" if rc in ("negated", "hedged") else "medium",
                            negation_detected=(rc == "negated"),
                            needs_user_check=rc in ("negated", "hedged"),
                            normalized_value=norm_val,
                            normalized_unit=norm_unit,
                            normalized_display=norm_disp,
                            note=tpl_note,
                        )
                    )
                verification.llm_verified_items = sum(
                    1 for it in verified_llm_items if it.quote_verified
                )
            else:
                verification.analysis_mode = (
                    "rules_only" if fallback_code == "disabled" else "hybrid_fallback"
                )
                logger.info(
                    "Basic fallback selected request_id=%s provider=basic attempted_providers=%s fallback_code=%s",
                    rid,
                    ",".join(attempted_providers) or "none",
                    fallback_code or "none",
                )
            logger.info(
                "AI provider resolved request_id=%s provider=%s model=%s mode=%s fallback_used=%s raw_items=%d verified_items=%d",
                rid,
                verification.provider,
                verification.model_name or "none",
                verification.analysis_mode,
                verification.fallback_used,
                verification.llm_raw_items,
                verification.llm_verified_items,
            )
        except Exception as exc:
            logger.error(
                "AI stage exception request_id=%s err=%s cause=%s",
                rid,
                type(exc).__name__,
                sanitize_error_text(exc),
            )
            verified_llm_items = []
            verification.llm_succeeded = False
            verification.provider = "basic"
            verification.fallback_used = bool(attempted_providers)
            verification.attempted_providers = attempted_providers
            verification.analysis_mode = "hybrid_fallback"
            verification.fallback_code = "other"
            verification.fallback_reason = (
                f"other: AI stage error ({type(exc).__name__}); fell back to Basic mode."
            )

    # Step 4: Merge rules + verified LLM items, add missing decisions
    try:
        merged_items = _merge_rule_and_llm_items(rule_items, verified_llm_items)
    except Exception as exc:
        logger.error(
            "AI merge exception request_id=%s err=%s cause=%s",
            REQUEST_ID_CTX.get(),
            type(exc).__name__,
            sanitize_error_text(exc),
        )
        merged_items = list(rule_items)
        verification.llm_succeeded = False
        verification.provider = "basic"
        verification.fallback_used = True
        verification.analysis_mode = "hybrid_fallback"
        verification.fallback_reason = (
            f"Merge error ({type(exc).__name__}); fell back to rule engine."
        )
    all_items = _append_missing_core_decisions(merged_items)

    # Baseline for reply-to-update comparison if any reply is present and previous_analysis wasn't supplied
    has_replies = bool(named_replies)
    previous_analysis = payload.previous_analysis
    if has_replies and previous_analysis is None:
        base_req = AnalyzeRequest(
            request_text=norm_request,
            reply_text=None,
            replies=[],
            use_llm=False,
        )
        previous_analysis = analyze_request(base_req)

    diff_summary: Optional[str] = None
    reply_diff: List[ReplyDiffRow] = []
    rep_resolved_cnt = 0
    rep_changed_cnt = 0
    rep_new_unclear_cnt = 0
    if has_replies and previous_analysis is not None:
        all_items, diff_summary, rep_resolved_cnt, rep_changed_cnt, rep_new_unclear_cnt = _apply_reply_diff(
            all_items, previous_analysis.review_items
        )
        reply_diff = build_reply_diff(all_items, previous_analysis.review_items)

    # Clear resolved unlimited-revisions red flags when a later reply confirms a revision cap
    rev_resolved = any(it.field == "revisions" and it.resolved_by_reply for it in all_items)
    if rev_resolved:
        red_flags = [
            rf
            for rf in red_flags
            if not (
                "unlimited" in rf.phrase.lower()
                and rf.quote_span.source == "request"
            )
        ]

    # Step 5: Conflict detection & display status propagation (needs_check / superseded / resolved_by_reply)
    conflicts = detect_conflicts(all_items, norm_request, "\n".join(txt for _, txt in named_replies))
    _apply_display_statuses(all_items, conflicts)
    if previous_analysis is not None:
        _preserve_stable_item_ids(all_items, previous_analysis.review_items)

    # Step 6: Build outputs strictly from verified confirmed items + ranked questions
    brief = build_brief(all_items)
    chk_confirmed, chk_to_confirm = build_checklist(all_items)
    prev_questions = previous_analysis.questions if previous_analysis else None
    questions, resolved_questions = build_questions(
        all_items, conflicts, prev_questions, red_flags=red_flags
    )
    q_templates, q_parts = build_question_templates(questions, has_replies=has_replies)
    readiness = compute_readiness_score(
        all_items,
        conflicts,
        red_flags,
        previous_score=previous_analysis.readiness.score if (has_replies and previous_analysis) else None,
        has_replies=has_replies,
        reply_diff=reply_diff,
        spam_report=spam_report,
    )
    reply_src_map: Dict[QuoteSource, str] = {src: txt for src, txt in named_replies if txt}
    prev_tr = previous_analysis.traceability if previous_analysis else None
    traceability = build_traceability(all_items, norm_request, reply_src_map, brief, previous_traceability=prev_tr)
    risk_report = build_risk_report(all_items, conflicts, red_flags, spam_report, questions)

    reply_summary: Optional[ReplySummaryStats] = None
    if has_replies:
        still_open = len(questions)
        ans_cnt = len(resolved_questions)
        if rep_resolved_cnt == 0 and rep_changed_cnt == 0 and rep_new_unclear_cnt == 0:
            sum_txt = "No new details found in this reply"
        else:
            sum_txt = (
                f"Resolved {rep_resolved_cnt}, changed {rep_changed_cnt}, "
                f"new unclear {rep_new_unclear_cnt}, still open {still_open}"
            )
        diff_summary = sum_txt
        reply_summary = ReplySummaryStats(
            resolved_count=rep_resolved_cnt,
            changed_count=rep_changed_cnt,
            new_unclear_count=rep_new_unclear_cnt,
            still_open_count=still_open,
            answered_questions_count=ans_cnt,
            summary_text=sum_txt,
        )

    non_missing = [it for it in all_items if it.status != "missing"]
    evidence = EvidenceSummary(
        rules_only=sum(1 for it in non_missing if it.source == "rules"),
        model_only=sum(1 for it in non_missing if it.source == "model" and it.quote_verified),
        both=sum(1 for it in non_missing if it.source == "both"),
        discarded_unverified=verification.llm_dropped_unverified,
        disagreements=sum(1 for it in all_items if it.disagreement),
        model_name=verification.model_name,
        provider=verification.provider,
        prompt_version=PROMPT_VERSION,
        latency_ms=int((time.monotonic() - started) * 1000),
    )

    return AnalyzeResponse(
        normalized_request=norm_request,
        normalized_reply=norm_reply,
        normalized_replies=norm_replies,
        review_items=all_items,
        conflicts=conflicts,
        brief=brief,
        checklist_confirmed=chk_confirmed,
        checklist_to_confirm=chk_to_confirm,
        questions=questions,
        resolved_questions=resolved_questions,
        question_templates=q_templates,
        question_template_parts=q_parts,
        reply_diff=reply_diff,
        red_flags=red_flags,
        spam_report=spam_report,
        traceability=traceability,
        risk_report=risk_report,
        readiness=readiness,
        verification=verification,
        evidence=evidence,
        language_notice=language_notice,
        diff_summary=diff_summary,
        reply_summary=reply_summary,
    )


def recompute_from_edits(payload: RecomputeRequest) -> AnalyzeResponse:
    """Recompute Brief, Checklist, Questions, Conflicts, and Readiness after user edits review items."""
    norm_request = normalize_text(payload.request_text)
    norm_reply = normalize_optional_text(payload.reply_text)
    norm_replies = [
        r for r in (normalize_optional_text(raw) for raw in payload.replies[:3]) if r
    ]
    combined_parts = [norm_request] + (norm_replies if norm_replies else ([norm_reply] if norm_reply else []))
    language_notice = detect_language_notice("\n".join(combined_parts))

    all_conflicts = detect_conflicts(
        payload.items, norm_request, "\n".join(norm_replies) if norm_replies else norm_reply
    )
    dismissed = set(payload.dismissed_conflict_ids)
    conflicts = [c for c in all_conflicts if c.id not in dismissed]
    _apply_display_statuses(payload.items, conflicts)
    brief = build_brief(payload.items)
    chk_confirmed, chk_to_confirm = build_checklist(payload.items)
    prev_questions = (
        payload.previous_analysis.questions if payload.previous_analysis else None
    )
    questions, resolved_questions = build_questions(
        payload.items, conflicts, prev_questions, red_flags=payload.red_flags
    )
    q_templates, q_parts = build_question_templates(
        questions,
        has_replies=bool(norm_replies or norm_reply),
    )
    has_replies_for_diff = bool(norm_replies or norm_reply)
    reply_diff = (
        build_reply_diff(payload.items, payload.previous_analysis.review_items)
        if (payload.previous_analysis is not None and has_replies_for_diff)
        else []
    )
    spam_rep = payload.spam_report or detect_spam_signals(
        norm_request,
        reply_text=norm_reply if not norm_replies else None,
        named_replies=[("reply_1", r) for r in norm_replies] if norm_replies else None,
    )
    readiness = compute_readiness_score(
        payload.items, conflicts, payload.red_flags, spam_report=spam_rep
    )
    rep_src_map: Dict[QuoteSource, str] = {}
    if norm_replies:
        for i, rt in enumerate(norm_replies):
            rep_src_map[(["reply_1", "reply_2", "reply_3"][i])] = rt  # type: ignore[index]
    elif norm_reply:
        rep_src_map["reply"] = norm_reply
    prev_tr = payload.previous_analysis.traceability if payload.previous_analysis else None
    traceability = build_traceability(payload.items, norm_request, rep_src_map, brief, previous_traceability=prev_tr)
    risk_report = build_risk_report(payload.items, conflicts, payload.red_flags, spam_rep, questions)

    non_missing = [it for it in payload.items if it.status != "missing"]
    evidence = EvidenceSummary(
        rules_only=sum(1 for it in non_missing if it.source == "rules"),
        model_only=sum(1 for it in non_missing if it.source == "model" and it.quote_verified),
        both=sum(1 for it in non_missing if it.source == "both"),
        discarded_unverified=payload.verification.llm_dropped_unverified if payload.verification else 0,
        disagreements=sum(1 for it in payload.items if it.disagreement),
        model_name=payload.verification.model_name if payload.verification else None,
        provider=payload.verification.provider if payload.verification else "basic",
        prompt_version=PROMPT_VERSION,
        latency_ms=0,
    )

    return AnalyzeResponse(
        normalized_request=norm_request,
        normalized_reply=norm_reply,
        normalized_replies=norm_replies,
        review_items=payload.items,
        conflicts=conflicts,
        brief=brief,
        checklist_confirmed=chk_confirmed,
        checklist_to_confirm=chk_to_confirm,
        questions=questions,
        resolved_questions=resolved_questions,
        question_templates=q_templates,
        question_template_parts=q_parts,
        reply_diff=reply_diff,
        red_flags=payload.red_flags,
        spam_report=spam_rep,
        traceability=traceability,
        risk_report=risk_report,
        readiness=readiness,
        verification=payload.verification or VerificationStats(),
        evidence=evidence,
        language_notice=language_notice,
        diff_summary=None,
    )
