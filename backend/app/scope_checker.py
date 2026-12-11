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
    ChangeImpactCategory,
    MAX_REPLY_LENGTH,
    ReviewItem,
    ScopeCheckItem,
    ScopeCheckRequest,
    ScopeCheckResponse,
    ScopeClassification,
)


_REASON_PHRASE_RE = re.compile(
    r"\b(?:because|since|due to|so that|for our)\s+([^.,;\n]{3,80})",
    re.IGNORECASE,
)

_REMOVAL_PREFIX_RE = re.compile(
    r"\b(?:remove|drop|cancel|cut|skip|omit|delete|exclude|without|no longer need|don't need|do not need)\b[^.;,\n]{0,28}$",
    re.IGNORECASE,
)


def _extract_change_reason(full_msg: str) -> Optional[str]:
    m = _REASON_PHRASE_RE.search(full_msg)
    return m.group(0).strip() if m else None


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
    full_msg: str = "",
) -> ScopeCheckItem:
    quote = (item.quote or "").strip()
    existing = confirmed_map.get(item.field)
    meta = FIELD_META[item.field]
    change_reason = _extract_change_reason(full_msg)
    prefix_window = full_msg[max(0, item.quote_span.start - 40) : item.quote_span.start] if full_msg and item.quote_span else ""
    is_removed = bool(item.negation_detected or _REMOVAL_PREFIX_RE.search(prefix_window))

    if item.status in ("unclear", "assumption") or is_removed or item.needs_user_check:
        classification: ScopeClassification = "unclear"
        rel_val = _find_related_feature_fragment(quote, existing) if existing else None
        if is_removed:
            rel_hint = f' (currently in brief: "{rel_val}")' if rel_val else ""
            change_cat: ChangeImpactCategory = "removed_requirement" if existing else "unclear_change"
            suggested = (
                f'This asks to exclude or drop "{quote}"{rel_hint}. '
                "Please confirm whether to remove it from the agreed scope."
            )
            exact_chg = f'Remove/exclude "{rel_val or quote}" -> "{quote}"'
            deliv_impact = f"Removes or disables {meta.label.lower()} from planned build."
            cost_opt = "Optional suggestion: review whether removing this item frees effort or triggers a change order."
            time_opt = "Optional suggestion: may reduce build hours slightly once confirmed."
            tasks = [f"Remove/skip {meta.label.lower()} ({quote})", "Update approved Brief baseline"]
            pot_risks = [f"Dependent modules tied to {meta.label.lower()} may require adjustment.", "Baseline sign-off is invalid until removal is confirmed."]
            rec_act = f'Confirm removal of "{quote}" in writing before removing tasks.'
        else:
            change_cat = "unclear_change"
            suggested = (
                f'Your note mentions "{quote}" for {meta.label.lower()}. '
                "Could you clarify the exact requirement before we decide whether to include or schedule it?"
            )
            exact_chg = f'Unclear addition/change: "{quote}"'
            deliv_impact = f"Needs clarification before estimating {meta.label.lower()} impact."
            cost_opt = "Optional suggestion: confirm exact specifics before estimating cost change."
            time_opt = "Optional suggestion: confirm exact specifics before estimating timeline change."
            tasks = [f"Clarify {meta.label.lower()} with client"]
            pot_risks = [f"Ambiguous wording (\"{quote}\") could trigger unquoted work."]
            rec_act = f'Send a clarification question on "{quote}" before approving any scope change.'
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            field=item.field,
            field_label=meta.label,
            classification=classification,
            change_category=change_cat,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            related_brief_field=existing.label if existing else None,
            related_existing_value=rel_val,
            previous_requirement=rel_val,
            updated_requirement=quote,
            exact_change=exact_chg,
            change_reason=change_reason,
            deliverable_impact=deliv_impact,
            potential_risks=pot_risks,
            recommended_action=rec_act,
            approval_status="pending_approval",
            suggested_cost_impact=cost_opt,
            suggested_timeline_impact=time_opt,
            affected_tasks=tasks,
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    if not existing:
        classification = "new_item"
        suggested = (
            f'This is outside the agreed scope ("{quote}"). '
            "Options: add it, swap it, or move it to a later phase."
        )
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            field=item.field,
            field_label=meta.label,
            classification=classification,
            change_category="new_requirement",
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            related_brief_field=None,
            related_existing_value=None,
            previous_requirement=None,
            updated_requirement=quote,
            exact_change=f'Added "{quote}" (not in baseline)',
            change_reason=change_reason,
            deliverable_impact=f"Adds new {meta.label.lower()} deliverable not included in original scope.",
            potential_risks=[
                "Potential scope expansion beyond the signed brief.",
                "Unbudgeted design, development, and QA hours if absorbed without re-quoting.",
            ],
            recommended_action="Decide whether to quote as a paid add-on, swap an existing item, or move to Phase 2.",
            approval_status="pending_approval",
            suggested_cost_impact="Optional suggestion: typically requires an add-on quote or swapping an existing feature.",
            suggested_timeline_impact="Optional suggestion: may extend delivery schedule depending on complexity.",
            affected_tasks=[f"Scope and design {quote}", "Update estimate & milestone plan"],
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    multi_value_fields = {"features", "integrations", "project_type"}
    if item.field in multi_value_fields:
        if _matches_multi_value_item(quote, existing):
            classification = "in_scope"
            change_cat = "in_scope"
            suggested = (
                f'This matches the agreed {meta.label.lower()} ("{existing.value}"). '
                "No scope change needed."
            )
            exact_chg = f'Confirmed existing: "{quote}"'
            deliv_impact = "No deliverable change — already covered in baseline."
            cost_opt = "Optional suggestion: no cost impact (within approved scope)."
            time_opt = "Optional suggestion: no schedule impact."
            tasks = []
            pot_risks = []
            rec_act = "No action needed — aligns with agreed scope."
        else:
            classification = "new_item"
            change_cat = "new_requirement"
            suggested = (
                f'This is outside the agreed scope ("{quote}"). '
                "Options: add it, swap it, or move it to a later phase."
            )
            exact_chg = f'New addition beyond "{existing.value}": "{quote}"'
            deliv_impact = f'Adds new feature/capability "{quote}" alongside "{existing.value}".'
            cost_opt = "Optional suggestion: consider quoting as a paid add-on or Phase 2 item."
            time_opt = "Optional suggestion: likely adds design, build, and QA time."
            tasks = [f"Implement & test {quote}", "Revise deliverables checklist"]
            pot_risks = [
                "Expands feature surface beyond approved baseline.",
                "May increase integration or regression testing effort.",
            ]
            rec_act = "Confirm with client whether to add via change order, swap scope, or defer to Phase 2."
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            field=item.field,
            field_label=meta.label,
            classification=classification,
            change_category=change_cat,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            related_brief_field=existing.label,
            related_existing_value=existing.value,
            previous_requirement=existing.value,
            updated_requirement=quote,
            exact_change=exact_chg,
            change_reason=change_reason,
            deliverable_impact=deliv_impact,
            potential_risks=pot_risks,
            recommended_action=rec_act,
            approval_status="pending_approval",
            suggested_cost_impact=cost_opt,
            suggested_timeline_impact=time_opt,
            affected_tasks=tasks,
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    # Single-value confirmed field: compare against confirmed brief value
    if _matches_single_value(item.field, quote, existing):
        classification = "in_scope"
        change_cat = "in_scope"
        suggested = (
            f'This matches the agreed {meta.label.lower()} ("{existing.value}"). '
            "No scope change needed."
        )
        exact_chg = f'Matches baseline "{existing.value}"'
        deliv_impact = "No change to agreed deliverable."
        cost_opt = "Optional suggestion: no cost change."
        time_opt = "Optional suggestion: no timeline change."
        tasks = []
        pot_risks = []
        rec_act = "No action needed — matches approved baseline."
    else:
        classification = "changes_existing"
        change_cat = "modified_requirement"
        suggested = (
            f'This changes the agreed {meta.label.lower()} from "{existing.value}" to "{quote}". '
            "Options: add/approve the updated scope, swap another item, or keep the original agreement."
        )
        exact_chg = f'"{existing.value}" -> "{quote}"'
        deliv_impact = f'Modifies agreed {meta.label.lower()} baseline from "{existing.value}" to "{quote}".'
        cost_opt = (
            "Optional suggestion: review pricing if scope increased or deadline compressed."
            if item.field in ("pages_or_scope", "deadline", "budget")
            else "Optional suggestion: confirm whether effort adjustment applies."
        )
        time_opt = (
            "Optional suggestion: milestone dates may need re-baselining."
            if item.field in ("pages_or_scope", "deadline", "features")
            else "Optional suggestion: check downstream dependencies."
        )
        tasks = [f"Update {meta.label.lower()} specification", "Re-approve updated Brief version"]
        pot_risks = [
            f'Diverges from agreed baseline ({meta.label.lower()}: "{existing.value}").',
            "Milestone commitments and effort estimate may no longer hold.",
        ]
        rec_act = f'Require written client approval on "{quote}" and issue updated brief version.'

    return ScopeCheckItem(
        id=f"scp-{item.id}",
        field=item.field,
        field_label=meta.label,
        classification=classification,
        change_category=change_cat,
        quote=quote,
        quote_span=item.quote_span,  # type: ignore[arg-type]
        related_brief_field=existing.label,
        related_existing_value=existing.value,
        previous_requirement=existing.value,
        updated_requirement=quote,
        exact_change=exact_chg,
        change_reason=change_reason,
        deliverable_impact=deliv_impact,
        potential_risks=pot_risks,
        recommended_action=rec_act,
        approval_status="pending_approval",
        suggested_cost_impact=cost_opt,
        suggested_timeline_impact=time_opt,
        affected_tasks=tasks,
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

    classified = [_classify_extracted_item(it, confirmed_map, norm_msg) for it in actionable]

    in_scope_cnt = sum(1 for c in classified if c.change_category == "in_scope")
    new_cnt = sum(1 for c in classified if c.change_category == "new_requirement")
    chg_cnt = sum(1 for c in classified if c.change_category == "modified_requirement")
    rem_cnt = sum(1 for c in classified if c.change_category == "removed_requirement")
    unc_cnt = sum(1 for c in classified if c.change_category == "unclear_change")

    if not classified:
        suggested_reply = (
            "No new deliverables, changed dates, or actionable scope changes detected in this message."
        )
        impact_summary = "No scope impact detected."
    else:
        lines: List[str] = ["Thanks for the update. Here is how this compares to our agreed brief:"]
        for c in classified:
            lines.append(f"- [{c.field_label}: \"{c.quote}\"] {c.suggested_response}")
        suggested_reply = "\n".join(lines)
        parts = []
        if new_cnt:
            parts.append(f"{new_cnt} new")
        if chg_cnt:
            parts.append(f"{chg_cnt} modified")
        if rem_cnt:
            parts.append(f"{rem_cnt} removed")
        if unc_cnt:
            parts.append(f"{unc_cnt} unclear")
        if in_scope_cnt:
            parts.append(f"{in_scope_cnt} in scope")
        impact_summary = f"Change summary ({payload.brief_version or 'baseline'}): {', '.join(parts)}."

    scope_expansion = new_cnt > 0 or chg_cnt > 0
    clar_qs: List[str] = []
    for c in classified:
        if c.change_category == "new_requirement":
            clar_qs.append(
                f'For {c.field_label} ("{c.quote}"), should we quote this as an add-on, swap an existing item, or move it to Phase 2?'
            )
        elif c.change_category == "modified_requirement":
            clar_qs.append(
                f'Please confirm changing {c.field_label} from "{c.previous_requirement}" to "{c.updated_requirement}", along with any timeline/budget adjustment.'
            )
        elif c.change_category == "removed_requirement":
            clar_qs.append(
                f'Please confirm whether "{c.quote}" should be permanently removed from the approved scope.'
            )
        elif c.change_category == "unclear_change":
            clar_qs.append(
                f'Could you clarify exact scope/details for "{c.quote}" ({c.field_label}) before approval?'
            )

    return ScopeCheckResponse(
        normalized_message=norm_msg,
        brief_version=payload.brief_version,
        items=classified,
        in_scope_count=in_scope_cnt,
        new_item_count=new_cnt,
        changes_existing_count=chg_cnt,
        removed_count=rem_cnt,
        unclear_count=unc_cnt,
        scope_expansion_detected=scope_expansion,
        clarification_questions=clar_qs,
        overall_impact_summary=impact_summary,
        suggested_reply=suggested_reply,
    )
