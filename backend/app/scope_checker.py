from __future__ import annotations

import re
from typing import Dict, List, Optional
from .conflict_detector import (
    _canonical_platform,
    _extract_content_actor,
    _extract_money_value,
    _extract_page_count,
    _normalize_deadline_token,
)
from .lexicon import FIELD_META
from .normalizer import normalize_text
from .rule_engine import run_rule_engine_on_source
from .schemas import (
    BriefField,
    MAX_REPLY_LENGTH,
    ReviewItem,
    ScopeCheckItem,
    ScopeCheckRequest,
    ScopeCheckResponse,
    ScopeClassification,
)


def _norm_phrase(s: str) -> str:
    return re.sub(r"[\s\-_]+", " ", s.lower()).strip()


def _matches_multi_value_item(quote: str, existing: BriefField) -> bool:
    q_norm = _norm_phrase(quote)
    candidates = list(existing.quotes or [])
    for part in (existing.value or "").split(";"):
        part_clean = re.sub(r"^\[[^\]]+\]\s*", "", part).strip()
        if part_clean:
            candidates.append(part_clean)
    for cand in candidates:
        c_norm = _norm_phrase(cand)
        if not c_norm:
            continue
        if q_norm == c_norm or q_norm in c_norm or c_norm in q_norm:
            return True
    return False


def _matches_single_value(field: str, quote: str, existing: BriefField) -> bool:
    ex_val = existing.value or ""
    if field == "pages_or_scope":
        q_cnt = _extract_page_count(quote)
        ex_cnt = _extract_page_count(ex_val)
        if q_cnt and ex_cnt:
            return q_cnt == ex_cnt
        return _norm_phrase(quote) == _norm_phrase(ex_val)

    if field == "budget":
        q_amt = _extract_money_value(quote)
        ex_amt = _extract_money_value(ex_val)
        if q_amt is not None and ex_amt is not None:
            return abs(q_amt - ex_amt) < 1e-6
        return _norm_phrase(quote) == _norm_phrase(ex_val)

    if field == "deadline":
        q_tok = _normalize_deadline_token(quote)
        ex_tok = _normalize_deadline_token(ex_val)
        if q_tok and ex_tok:
            return q_tok == ex_tok
        return _norm_phrase(quote) == _norm_phrase(ex_val)

    if field == "platform_or_stack":
        return _canonical_platform(quote) == _canonical_platform(ex_val)

    if field == "content_owner":
        q_act = _extract_content_actor(quote)
        ex_act = _extract_content_actor(ex_val)
        if q_act and ex_act:
            return q_act == ex_act

    if field == "revisions":
        q_nums = re.findall(r"\d+", quote)
        ex_nums = re.findall(r"\d+", ex_val)
        if q_nums and ex_nums:
            return q_nums == ex_nums

    return _norm_phrase(quote) in _norm_phrase(ex_val) or _norm_phrase(ex_val) in _norm_phrase(quote)


def _find_related_feature_fragment(quote: str, existing: BriefField) -> Optional[str]:
    q_words = {w for w in re.findall(r"[a-z]{3,}", quote.lower()) if w not in {"no", "not", "need", "want", "for", "the", "now", "with", "without"}}
    for cand in (existing.quotes or []) + (existing.value or "").split(";"):
        c_words = set(re.findall(r"[a-z]{3,}", cand.lower()))
        if q_words & c_words:
            return cand.strip()
    return existing.value


def _classify_extracted_item(
    item: ReviewItem,
    confirmed_map: Dict[str, BriefField],
) -> ScopeCheckItem:
    quote = (item.quote or "").strip()
    existing = confirmed_map.get(item.field)
    meta = FIELD_META[item.field]

    if item.status == "unclear" or item.negation_detected or item.needs_user_check:
        classification: ScopeClassification = "unclear"
        rel_val = _find_related_feature_fragment(quote, existing) if existing else None
        if item.negation_detected:
            rel_hint = f" (currently in brief: \"{rel_val}\")" if rel_val else ""
            suggested = (
                f"This asks to exclude or drop \"{quote}\"{rel_hint}. "
                "Please confirm whether to remove it from the agreed scope."
            )
        else:
            suggested = (
                f"Your note mentions \"{quote}\" for {meta.label.lower()}. "
                "Could you clarify the exact requirement before we decide whether to include or schedule it?"
            )
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            field=item.field,
            field_label=meta.label,
            classification=classification,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            related_brief_field=existing.label if existing else None,
            related_existing_value=rel_val,
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    if not existing:
        classification = "new_item"
        suggested = (
            f"This is outside the agreed scope (\"{quote}\"). "
            "Options: add it, swap it, or move it to a later phase."
        )
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            field=item.field,
            field_label=meta.label,
            classification=classification,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            related_brief_field=None,
            related_existing_value=None,
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    multi_value_fields = {"features", "integrations", "project_type"}
    if item.field in multi_value_fields:
        if _matches_multi_value_item(quote, existing):
            classification = "in_scope"
            suggested = (
                f"This matches the agreed {meta.label.lower()} (\"{existing.value}\"). "
                "No scope change needed."
            )
        else:
            classification = "new_item"
            suggested = (
                f"This is outside the agreed scope (\"{quote}\"). "
                "Options: add it, swap it, or move it to a later phase."
            )
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            field=item.field,
            field_label=meta.label,
            classification=classification,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            related_brief_field=existing.label,
            related_existing_value=existing.value,
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    # Single-value confirmed field: compare against confirmed brief value
    if _matches_single_value(item.field, quote, existing):
        classification = "in_scope"
        suggested = (
            f"This matches the agreed {meta.label.lower()} (\"{existing.value}\"). "
            "No scope change needed."
        )
    else:
        classification = "changes_existing"
        suggested = (
            f"This changes the agreed {meta.label.lower()} from \"{existing.value}\" to \"{quote}\". "
            "Options: add/approve the updated scope, swap another item, or keep the original agreement."
        )

    return ScopeCheckItem(
        id=f"scp-{item.id}",
        field=item.field,
        field_label=meta.label,
        classification=classification,
        quote=quote,
        quote_span=item.quote_span,  # type: ignore[arg-type]
        related_brief_field=existing.label,
        related_existing_value=existing.value,
        suggested_response=suggested,
        reason_code=item.reason_code,
    )


def run_scope_check(payload: ScopeCheckRequest) -> ScopeCheckResponse:
    """Compare a follow-up client message against the current/locked confirmed brief using deterministic templates."""
    norm_msg = normalize_text(payload.new_message, max_len=MAX_REPLY_LENGTH)
    if not norm_msg:
        raise ValueError("Please paste a follow-up client message to check against the brief.")

    confirmed_map: Dict[str, BriefField] = {
        bf.field: bf
        for bf in payload.confirmed_brief
        if bf.status == "confirmed" and bf.value and bf.value.strip().lower() != "to be confirmed"
    }

    extracted_items, _ = run_rule_engine_on_source(norm_msg, "reply", "scp")
    actionable = [
        it
        for it in extracted_items
        if it.status != "missing"
        and not it.is_context
        and it.category != "context"
        and it.quote
        and it.quote_span is not None
    ]

    classified = [_classify_extracted_item(it, confirmed_map) for it in actionable]

    in_scope_cnt = sum(1 for c in classified if c.classification == "in_scope")
    new_cnt = sum(1 for c in classified if c.classification == "new_item")
    chg_cnt = sum(1 for c in classified if c.classification == "changes_existing")
    unc_cnt = sum(1 for c in classified if c.classification == "unclear")

    if not classified:
        suggested_reply = (
            "No new deliverables, changed dates, or actionable scope changes detected in this message."
        )
    else:
        lines: List[str] = ["Thanks for the update. Here is how this compares to our agreed brief:"]
        for c in classified:
            lines.append(f"- [{c.field_label}: \"{c.quote}\"] {c.suggested_response}")
        suggested_reply = "\n".join(lines)

    return ScopeCheckResponse(
        normalized_message=norm_msg,
        brief_version=payload.brief_version,
        items=classified,
        in_scope_count=in_scope_cnt,
        new_item_count=new_cnt,
        changes_existing_count=chg_cnt,
        unclear_count=unc_cnt,
        suggested_reply=suggested_reply,
    )
