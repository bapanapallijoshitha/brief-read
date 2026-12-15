from __future__ import annotations

import re
from typing import Dict, List, Optional
from .conflict_detector import (
    _canonical_platform,
    _extract_content_actor,
    _extract_money_value,
    _extract_page_count,
    _normalize_deadline_token,
    detect_conflicts,
)
from .lexicon import FIELD_META
from .normalizer import normalize_text
from .rule_engine import run_rule_engine_on_source
from .schemas import (
    BriefField,
    ChangeImpactCategory,
    MAX_REPLY_LENGTH,
    QuoteSpan,
    ReviewItem,
    ScopeChangeLabel,
    ScopeCheckItem,
    ScopeCheckRequest,
    ScopeCheckResponse,
    ScopeClassification,
    TraceabilityEntry,
)


_REASON_PHRASE_RE = re.compile(
    r"\b(?:because|since|due to|so that|for our)\s+([^.,;\n]{3,80})",
    re.IGNORECASE,
)

_REMOVAL_PREFIX_RE = re.compile(
    r"\b(?:remove|drop|cancel|cut|skip|omit|delete|exclude|without|no longer need|don't need|do not need)\b[^.;,\n]{0,28}$",
    re.IGNORECASE,
)

_PAGE_TOKEN_RE = re.compile(
    r"\b(home|landing|about|services?|pricing|contact|faq|blog|portfolio|projects?|products?|gallery|testimonials?|team|checkout|cart|login|signup|register)\b",
    re.IGNORECASE,
)

_TRAILING_REMOVAL_SUFFIX_RE = re.compile(
    r"^\s*(?:is|are|was|were)?\s*(?:no\s+longer\s+(?:needed|required)|not\s+(?:needed|required)|isn't\s+(?:needed|required)|aren't\s+(?:needed|required)|can\s+be\s+(?:removed|dropped|skipped|excluded|omitted|left\s+out)|to\s+be\s+(?:removed|dropped|skipped|excluded|omitted|left\s+out)|is\s+out\s+of\s+scope)\b",
    re.IGNORECASE,
)

_TRANSITION_FROM_TO_RE = re.compile(
    r"\b(?:from|moved\s+from|changed\s+from|switch(?:ed|ing)?\s+from|updat(?:e|ed)\s+from)\s+([^:.,;\n]{2,35}?)\s+\bto\b\s+([^:.,;\n]{2,35})",
    re.IGNORECASE,
)
_TRANSITION_REPLACE_WITH_RE = re.compile(
    r"\b(?:replace|swap|switch|trade)\s+([^:.,;\n]{2,35}?)\s+\b(?:with|for|to)\b\s+([^:.,;\n]{2,35})",
    re.IGNORECASE,
)
_TRANSITION_INSTEAD_OF_RE = re.compile(
    r"([^:.,;\n]{2,35}?)\s+\binstead\s+of\b\s+([^:.,;\n]{2,35})",
    re.IGNORECASE,
)

_WEBSITE_FAMILY_CUES = (
    "website",
    "site",
    "portfolio",
    "e-commerce",
    "ecommerce",
    "online store",
    "webshop",
    "web shop",
    "landing page",
    "web app",
    "web application",
    "portal",
    "mobile app",
    "app",
)

_ANAPHORIC_PROJECT_REFS = (
    "website",
    "site",
    "web site",
    "the website",
    "the site",
    "this website",
    "this site",
    "web app",
    "the web app",
    "the portal",
    "the store",
    "the platform",
    "mobile app",
    "the mobile app",
)


def _removal_suffix_window(full_msg: str, span_end: int) -> str:
    raw = full_msg[span_end : min(len(full_msg), span_end + 36)]
    return re.split(r"[:.;,\n]", raw)[0]


def _apply_reply_transitions(norm_msg: str, items: List[ReviewItem]) -> None:
    """
    Reconcile explicit within-reply transitions ('from X to Y', 'replace X with Y', 'Y instead of X')
    so the replaced old value does not generate bogus Unchanged entries or self-contradictions.
    """
    multi_fields = {"features", "integrations", "pages_or_scope"}
    msg_start_offset_spans: List[Tuple[int, int, int, int, bool]] = []
    # Tuple: (old_start, old_end, new_start, new_end, is_swap_or_replace)
    for rx, swap_flag in (
        (_TRANSITION_FROM_TO_RE, False),
        (_TRANSITION_REPLACE_WITH_RE, True),
        (_TRANSITION_INSTEAD_OF_RE, True),
    ):
        for m in rx.finditer(norm_msg):
            if rx is _TRANSITION_INSTEAD_OF_RE:
                n_s, n_e = m.span(1)
                o_s, o_e = m.span(2)
            else:
                o_s, o_e = m.span(1)
                n_s, n_e = m.span(2)
            msg_start_offset_spans.append((o_s, o_e, n_s, n_e, swap_flag))

    for o_s, o_e, n_s, n_e, swap_flag in msg_start_offset_spans:
        old_items = [
            it
            for it in items
            if it.quote_span is not None
            and it.superseded_by is None
            and not (it.quote_span.end <= o_s or o_e <= it.quote_span.start)
        ]
        new_items = [
            it
            for it in items
            if it.quote_span is not None
            and it.superseded_by is None
            and not (it.quote_span.end <= n_s or n_e <= it.quote_span.start)
        ]
        for old_it in old_items:
            partner = next(
                (nw for nw in new_items if nw.id != old_it.id and nw.field == old_it.field),
                None,
            )
            if partner is None:
                continue
            if swap_flag and old_it.field in multi_fields:
                old_it.negation_detected = True
                old_it.status = "unclear"
                old_it.reason_code = "negated"
                old_it.needs_user_check = True
            else:
                old_it.superseded_by = partner.id


_EXPLICIT_REMOVAL_CLAUSE_RE = re.compile(
    r"\b(?:no\s+longer\s+need|remove|drop|delete|omit|cancel|cut|exclude|replace|swap|instead\s+of|out\s+of\s+scope)\b",
    re.IGNORECASE,
)


def _removal_prefix_window(full_msg: str, span_start: int) -> str:
    """Slice immediate pre-span clause without crossing punctuation or 'and add/include' transitions."""
    raw = full_msg[max(0, span_start - 40) : span_start]
    # Stop at the latest clause/sentence separator or transition to an additive/keep action
    parts = re.split(
        r"[:.;,\n]|\b(?:and|plus|then|also)\s+(?:add|include|keep|want|need)\b",
        raw,
        flags=re.IGNORECASE,
    )
    return parts[-1] if parts else raw


def _extract_named_page_tokens(text: str) -> List[str]:
    seen: set[str] = set()
    out: List[str] = []
    for m in _PAGE_TOKEN_RE.finditer(text or ""):
        tok = m.group(1).lower().rstrip("s") if m.group(1).lower() in ("services", "projects", "products", "testimonials") else m.group(1).lower()
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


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
    if existing.field == "project_type" and q_norm in _ANAPHORIC_PROJECT_REFS:
        for cand in candidates:
            c_norm = _norm_phrase(cand)
            if any(cue in c_norm for cue in _WEBSITE_FAMILY_CUES):
                return True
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
    q_words = {w for w in re.findall(r"[a-z]{3,}", quote.lower()) if w not in {"no", "not", "need", "want", "for", "the", "now", "with", "without", "page"}}
    candidates = [c.strip() for c in ((existing.quotes or []) + (existing.value or "").split(";")) if c.strip()]
    for cand in candidates:
        c_words = set(re.findall(r"[a-z]{3,}", cand.lower()))
        if q_words & c_words:
            return cand
    if existing.field in ("features", "integrations", "project_type") and len(candidates) > 1:
        return None
    if existing.field in ("features", "integrations", "project_type") and candidates:
        # Don't falsely link e.g. 'blog' to unrelated 'contact form' if zero token overlap
        c_words = set(re.findall(r"[a-z]{3,}", candidates[0].lower()))
        if q_words and not (q_words & c_words):
            return None
    return existing.value


def _resolve_baseline_req_id(
    field: str,
    quote: str,
    baseline_requirements: List[TraceabilityEntry],
    used_req_ids: set[str],
    new_counter: List[int],
) -> str:
    """Match baseline requirement by field + token similarity first; only unseen requirements get new IDs."""
    q_words = set(re.findall(r"[a-z0-9]{3,}", quote.lower())) - {"page", "pages"}
    best_code: Optional[str] = None
    best_overlap = -1
    for tr in baseline_requirements:
        if tr.field != field:
            continue
        code = tr.req_code or tr.item_id
        if not code or code in used_req_ids:
            continue
        tr_words = set(
            re.findall(
                r"[a-z0-9]{3,}",
                f"{tr.supporting_evidence or ''} {tr.final_decision or ''}".lower(),
            )
        ) - {"page", "pages"}
        overlap = len(q_words & tr_words)
        if field == "pages_or_scope" and _extract_page_count(quote) and _extract_page_count(tr.supporting_evidence or ""):
            overlap = max(overlap, 1)
        if overlap > best_overlap:
            best_overlap = overlap
            best_code = code

    if best_code and (best_overlap > 0 or field not in ("features", "integrations", "project_type", "pages_or_scope")):
        used_req_ids.add(best_code)
        return best_code

    new_counter[0] += 1
    return f"REQ-NEW-{new_counter[0]:03d}"


def _classify_extracted_item(
    item: ReviewItem,
    confirmed_map: Dict[str, BriefField],
    full_msg: str = "",
    req_id: Optional[str] = None,
) -> ScopeCheckItem:
    quote = (item.quote or "").strip()
    existing = confirmed_map.get(item.field)
    meta = FIELD_META[item.field]
    change_reason = _extract_change_reason(full_msg)
    prefix_window = _removal_prefix_window(full_msg, item.quote_span.start) if full_msg and item.quote_span else ""
    suffix_window = _removal_suffix_window(full_msg, item.quote_span.end) if full_msg and item.quote_span else ""
    is_removed = bool(
        item.negation_detected
        or _REMOVAL_PREFIX_RE.search(prefix_window)
        or _TRAILING_REMOVAL_SUFFIX_RE.search(suffix_window)
    )

    if item.status in ("unclear", "assumption") or is_removed or item.needs_user_check:
        classification: ScopeClassification = "unclear"
        rel_val = _find_related_feature_fragment(quote, existing) if existing else None
        if is_removed:
            rel_hint = f' (currently in brief: "{rel_val}")' if rel_val else ""
            change_cat: ChangeImpactCategory = "removed_requirement" if existing else "unclear_change"
            chg_lbl: ScopeChangeLabel = "Removed" if existing else "Unclear change"
            # Explicit removals ("We no longer need the Contact page", "remove Contact", "drop X") on pages or explicit cues
            # are confirmed change actions ("changes_existing"), whereas ambiguous negated feature phrasing keeps "unclear".
            is_explicit_removal = bool(
                existing
                and (
                    item.field == "pages_or_scope"
                    or _EXPLICIT_REMOVAL_CLAUSE_RE.search(f"{prefix_window} {quote} {suffix_window}")
                )
                and not (item.field == "features" and quote.lower().startswith("drop "))
            )
            eff_cls: ScopeClassification = "changes_existing" if is_explicit_removal else "unclear"
            stripped_quote = re.sub(
                r"^(?:we\s+|i\s+|client\s+)?(?:no\s+longer\s+need|don't\s+need|do\s+not\s+need|don't\s+want|do\s+not\s+want|without|remove|drop|exclude|skip|omit|delete|no|not)\s+(?:the\s+|a\s+|an\s+)?",
                "",
                quote,
                flags=re.IGNORECASE,
            ).strip(" .,;:-") or quote
            prev_req = stripped_quote if (rel_val and ("," in rel_val or ";" in rel_val)) else (rel_val or stripped_quote)
            suggested = (
                f'This asks to exclude or drop "{stripped_quote}"{rel_hint}. '
                "Please confirm whether to remove it from the agreed scope."
            )
            exact_chg = f'Remove/exclude "{prev_req}"' + (f' (from baseline: "{rel_val}")' if rel_val and rel_val != prev_req else "")
            deliv_impact = f"Removes {meta.label.lower()} item from planned deliverables if approved."
            cost_opt = "Estimated impact (estimate): may reduce effort slightly if work has not started (estimate)."
            time_opt = "Estimated impact (estimate): may free a small amount of schedule buffer once confirmed (estimate)."
            tasks = [f"Remove/skip {meta.label.lower()} ({stripped_quote})", "Update approved Brief baseline"]
            pot_risks = [f"Dependent modules tied to {meta.label.lower()} may require adjustment.", "Baseline sign-off is invalid until removal is confirmed."]
            rec_act = f'Confirm removal of "{stripped_quote}" in writing before removing tasks.'
            eff_reason = change_reason or (f'Client requested removal in reply ("{quote}")' if chg_lbl == "Removed" else None)
            return ScopeCheckItem(
                id=f"scp-{item.id}",
                requirement_id=req_id,
                field=item.field,
                field_label=meta.label,
                classification=eff_cls,
                change_category=change_cat,
                change_label=chg_lbl,
                quote=quote,
                quote_span=item.quote_span,  # type: ignore[arg-type]
                quote_verified=bool(item.quote_verified),
                needs_review=True,
                related_brief_field=existing.label if existing else None,
                related_existing_value=rel_val,
                previous_requirement=prev_req if chg_lbl == "Removed" else rel_val,
                updated_requirement=None if chg_lbl == "Removed" else quote,
                exact_change=exact_chg,
                change_reason=eff_reason,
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
        else:
            change_cat = "unclear_change"
            chg_lbl = "Unclear change"
            suggested = (
                f'Your note mentions "{quote}" for {meta.label.lower()}. '
                "Could you clarify the exact requirement before we decide whether to include or schedule it?"
            )
            exact_chg = f'Unclear addition/change: "{quote}"'
            deliv_impact = f"Needs clarification before estimating {meta.label.lower()} impact."
            cost_opt = "Estimate pending: clarify specifics before estimating budget impact (estimate)."
            time_opt = "Estimate pending: clarify specifics before estimating timeline impact (estimate)."
            tasks = [f"Clarify {meta.label.lower()} with client"]
            pot_risks = [f"Ambiguous wording (\"{quote}\") could trigger unquoted work."]
            rec_act = f'Send a clarification question on "{quote}" before approving any scope change.'
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            requirement_id=req_id,
            field=item.field,
            field_label=meta.label,
            classification=classification,
            change_category=change_cat,
            change_label=chg_lbl,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            quote_verified=bool(item.quote_verified),
            needs_review=True,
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
            requirement_id=req_id,
            field=item.field,
            field_label=meta.label,
            classification=classification,
            change_category="new_requirement",
            change_label="Added",
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            quote_verified=bool(item.quote_verified),
            needs_review=True,
            related_brief_field=None,
            related_existing_value=None,
            previous_requirement=None,
            updated_requirement=quote,
            exact_change=f'Added "{quote}" (not in baseline)',
            change_reason=change_reason,
            deliverable_impact=f"Adds new {meta.label.lower()} deliverable not included in baseline.",
            potential_risks=[
                "Potential scope expansion beyond the signed brief.",
                "Unbudgeted design, development, and QA hours if absorbed without re-quoting.",
            ],
            recommended_action="Decide whether to approve via change order, swap an existing item, or defer to Phase 2.",
            approval_status="pending_approval",
            suggested_cost_impact="Estimated impact (estimate): likely increases project effort/budget — review before quoting.",
            suggested_timeline_impact="Estimated impact (estimate): may add about 1–3 days depending on complexity (estimate).",
            affected_tasks=[f"Scope and design {quote}", "Update estimate & milestone plan"],
            suggested_response=suggested,
            reason_code=item.reason_code,
        )

    multi_value_fields = {"features", "integrations", "project_type"}
    if item.field in multi_value_fields:
        if _matches_multi_value_item(quote, existing):
            classification = "in_scope"
            change_cat = "in_scope"
            chg_lbl = "Unchanged"
            suggested = (
                f'This matches the agreed {meta.label.lower()} ("{existing.value}"). '
                "No scope change needed."
            )
            exact_chg = f'Matches baseline "{quote}"'
            deliv_impact = "No deliverable change — already covered in baseline."
            cost_opt = "Estimate note (estimate): no cost impact expected (within baseline)."
            time_opt = "Estimate note (estimate): no schedule impact expected."
            tasks = []
            pot_risks = []
            rec_act = "No action needed — aligns with agreed scope."
        else:
            classification = "new_item"
            change_cat = "new_requirement"
            chg_lbl = "Added"
            suggested = (
                f'This is outside the agreed scope ("{quote}"). '
                "Options: add it, swap it, or move it to a later phase."
            )
            exact_chg = f'Added "{quote}" beyond baseline'
            deliv_impact = f'Adds new capability "{quote}" alongside "{existing.value}".'
            cost_opt = "Estimated impact (estimate): may require an add-on quote or scope swap."
            time_opt = "Estimated impact (estimate): may add about 1–3 days of design, build, and QA (estimate)."
            tasks = [f"Implement & test {quote}", "Revise deliverables checklist"]
            pot_risks = [
                "Expands feature surface beyond approved baseline.",
                "May increase integration or regression testing effort.",
            ]
            rec_act = "Confirm whether to approve as change order, swap scope, or defer to Phase 2."
        return ScopeCheckItem(
            id=f"scp-{item.id}",
            requirement_id=req_id,
            field=item.field,
            field_label=meta.label,
            classification=classification,
            change_category=change_cat,
            change_label=chg_lbl,
            quote=quote,
            quote_span=item.quote_span,  # type: ignore[arg-type]
            quote_verified=bool(item.quote_verified),
            needs_review=(chg_lbl != "Unchanged"),
            related_brief_field=existing.label,
            related_existing_value=existing.value,
            previous_requirement=existing.value if chg_lbl == "Unchanged" else None,
            updated_requirement=(
                existing.value
                if (chg_lbl == "Unchanged" and item.field == "project_type" and _norm_phrase(quote) in ("website", "site", "web site", "the website", "the site"))
                else quote
            ),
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

    # Named page additions / checks (e.g. "Blog page", "FAQ page") are tracked as independent deliverables
    if item.field == "pages_or_scope" and _extract_page_count(quote) is None:
        quote_pages = _extract_named_page_tokens(quote)
        if quote_pages:
            existing_pages = set(_extract_named_page_tokens(
                f"{existing.value or ''} {' '.join(existing.quotes or [])}"
            ))
            if existing_pages and all(p in existing_pages for p in quote_pages):
                return ScopeCheckItem(
                    id=f"scp-{item.id}",
                    requirement_id=req_id,
                    field=item.field,
                    field_label=meta.label,
                    classification="in_scope",
                    change_category="in_scope",
                    change_label="Unchanged",
                    quote=quote,
                    quote_span=item.quote_span,  # type: ignore[arg-type]
                    quote_verified=bool(item.quote_verified),
                    needs_review=False,
                    related_brief_field=existing.label,
                    related_existing_value=existing.value,
                    previous_requirement=existing.value,
                    updated_requirement=quote,
                    exact_change=f'Matches baseline "{quote}"',
                    change_reason=change_reason,
                    deliverable_impact="No deliverable change — already covered in agreed pages.",
                    potential_risks=[],
                    recommended_action="No action needed — aligns with agreed scope.",
                    approval_status="pending_approval",
                    suggested_cost_impact="Estimate note (estimate): no cost impact expected (within baseline).",
                    suggested_timeline_impact="Estimate note (estimate): no schedule impact expected.",
                    affected_tasks=[],
                    suggested_response=f'This matches the agreed {meta.label.lower()} ("{existing.value}"). No scope change needed.',
                    reason_code=item.reason_code,
                )
            new_only_pages = [p for p in quote_pages if p not in existing_pages]
            added_desc = (
                ", ".join(f"{p.title()} page" for p in new_only_pages)
                if new_only_pages and len(new_only_pages) < len(quote_pages)
                else quote
            )
            return ScopeCheckItem(
                id=f"scp-{item.id}",
                requirement_id=req_id,
                field=item.field,
                field_label=meta.label,
                classification="new_item",
                change_category="new_requirement",
                change_label="Added",
                quote=quote,
                quote_span=item.quote_span,  # type: ignore[arg-type]
                quote_verified=bool(item.quote_verified),
                needs_review=True,
                related_brief_field=existing.label,
                related_existing_value=existing.value,
                previous_requirement=None,
                updated_requirement=added_desc,
                exact_change=f'Added new deliverable "{added_desc}" (not in baseline "{existing.value}")',
                change_reason=change_reason,
                deliverable_impact=f'Adds new page deliverable "{added_desc}" alongside "{existing.value}".',
                potential_risks=[
                    "Expands page deliverables beyond approved baseline.",
                    "Unbudgeted design, copy layout, and QA effort if absorbed without re-quoting.",
                ],
                recommended_action="Decide whether to approve as an added deliverable, swap a page, or defer to Phase 2.",
                approval_status="pending_approval",
                suggested_cost_impact="Estimated impact (estimate): adding a new page deliverable may increase design/build effort — review before quoting.",
                suggested_timeline_impact="Estimated impact (estimate): may add about 1–2 days depending on page layout and content (estimate).",
                affected_tasks=[f"Design & build {quote}", "Update deliverables checklist"],
                suggested_response=f'This adds a new page deliverable outside the agreed scope ("{quote}"). Options: approve as add-on, swap an existing page, or move to Phase 2.',
                reason_code=item.reason_code,
            )

    # Single-value confirmed field: compare against confirmed brief value
    if _matches_single_value(item.field, quote, existing):
        classification = "in_scope"
        change_cat = "in_scope"
        chg_lbl = "Unchanged"
        suggested = (
            f'This matches the agreed {meta.label.lower()} ("{existing.value}"). '
            "No scope change needed."
        )
        exact_chg = f'Matches baseline "{existing.value}"'
        deliv_impact = "No change to agreed deliverable."
        cost_opt = "Estimate note (estimate): no cost change expected."
        time_opt = "Estimate note (estimate): no timeline change expected."
        tasks = []
        pot_risks = []
        rec_act = "No action needed — matches approved baseline."
    else:
        classification = "changes_existing"
        change_cat = "modified_requirement"
        chg_lbl = "Modified"
        suggested = (
            f'This changes the agreed {meta.label.lower()} from "{existing.value}" to "{quote}". '
            "Options: add/approve the updated scope, swap another item, or keep the original agreement."
        )
        exact_chg = f'"{existing.value}" -> "{quote}"'
        deliv_impact = f'Modifies agreed {meta.label.lower()} baseline from "{existing.value}" to "{quote}".'
        cost_opt = (
            "Estimated impact (estimate): effort/budget may change if scope increased or deadline compressed."
            if item.field in ("pages_or_scope", "deadline", "budget")
            else "Estimated impact (estimate): check whether effort adjustment applies."
        )
        time_opt = (
            "Estimated impact (estimate): milestone schedule may shift slightly (estimate) once confirmed."
            if item.field in ("pages_or_scope", "deadline", "features")
            else "Estimated impact (estimate): check downstream schedule dependencies."
        )
        tasks = [f"Update {meta.label.lower()} specification", "Re-approve updated Brief version"]
        pot_risks = [
            f'Diverges from agreed baseline ({meta.label.lower()}: "{existing.value}").',
            "Milestone commitments and effort estimate may no longer hold.",
        ]
        rec_act = f'Require written client approval on "{quote}" before updating brief.'

    return ScopeCheckItem(
        id=f"scp-{item.id}",
        requirement_id=req_id,
        field=item.field,
        field_label=meta.label,
        classification=classification,
        change_category=change_cat,
        change_label=chg_lbl,
        quote=quote,
        quote_span=item.quote_span,  # type: ignore[arg-type]
        quote_verified=bool(item.quote_verified),
        needs_review=(chg_lbl != "Unchanged"),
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


def _find_missing_baseline_removals_for_replace(
    confirmed_map: Dict[str, BriefField],
    classified: List[ScopeCheckItem],
    baseline_requirements: List[TraceabilityEntry],
    used_req_ids: set[str],
    new_counter: List[int],
) -> List[ScopeCheckItem]:
    """
    When reply_mode == 'replace', flag baseline deliverables/fields omitted from the new scope as Removed
    (flagged needs_review=True; quote_verified=False so no fake client quote is claimed).
    """
    removed_items: List[ScopeCheckItem] = []
    classified_fields = {c.field for c in classified}
    classified_quotes_by_field: Dict[str, List[str]] = {}
    for c in classified:
        classified_quotes_by_field.setdefault(c.field, []).append(c.quote.lower())

    for field, bf in confirmed_map.items():
        if field in ("about_client", "target_audience"):
            continue
        meta = FIELD_META.get(field)  # type: ignore[arg-type]
        if not meta:
            continue

        if field in ("features", "integrations"):
            raw_parts = [p.strip() for p in (bf.value or "").split(";") if p.strip()]
            new_quotes = classified_quotes_by_field.get(field, [])
            for p_idx, part in enumerate(raw_parts, start=1):
                part_clean = re.sub(r"^\[[^\]]+\]\s*", "", part).strip()
                p_words = set(re.findall(r"[a-z0-9]{3,}", part_clean.lower()))
                matched = any(
                    _norm_phrase(part_clean) in _norm_phrase(nq)
                    or _norm_phrase(nq) in _norm_phrase(part_clean)
                    or bool(p_words & set(re.findall(r"[a-z0-9]{3,}", nq)))
                    for nq in new_quotes
                )
                if not matched:
                    req_id = _resolve_baseline_req_id(field, part_clean, baseline_requirements, used_req_ids, new_counter)
                    removed_items.append(
                        ScopeCheckItem(
                            id=f"scp-rem-{field}-{p_idx}",
                            requirement_id=req_id,
                            field=field,  # type: ignore[arg-type]
                            field_label=meta.label,
                            classification="changes_existing",
                            change_category="removed_requirement",
                            change_label="Removed",
                            quote=part_clean,
                            quote_span=QuoteSpan(start=0, end=0, source="request", text=part_clean),
                            quote_verified=False,
                            needs_review=True,
                            related_brief_field=bf.label,
                            related_existing_value=part_clean,
                            previous_requirement=part_clean,
                            updated_requirement=None,
                            exact_change=f'Omitted in full replacement scope (needs your review): "{part_clean}"',
                            deliverable_impact=f'Baseline {meta.label.lower()} item "{part_clean}" is absent from replacement message.',
                            potential_risks=[
                                "Unintentional omission in replacement message could drop agreed work.",
                                "Needs your review before removing from the working brief.",
                            ],
                            recommended_action=f'Needs your review: confirm whether to drop "{part_clean}" or restore it.',
                            approval_status="pending_approval",
                            suggested_cost_impact="Estimated impact (estimate): may reduce effort slightly if confirmed removed (estimate).",
                            suggested_timeline_impact="Estimated impact (estimate): may shorten schedule slightly once removal is approved (estimate).",
                            affected_tasks=[f"Confirm removal of {part_clean} with client"],
                            suggested_response=f'Your new message did not mention "{part_clean}". Should we remove it from the scope?',
                        )
                    )
        elif field == "pages_or_scope":
            baseline_pages = _extract_named_page_tokens(bf.value or "")
            if len(baseline_pages) >= 2:
                new_page_tokens = set()
                for nq in classified_quotes_by_field.get("pages_or_scope", []):
                    new_page_tokens.update(_extract_named_page_tokens(nq))
                for bp_idx, bp in enumerate(baseline_pages, start=1):
                    bp_display = {
                        "project": "Projects",
                        "service": "Services",
                        "product": "Products",
                        "testimonial": "Testimonials",
                    }.get(bp, bp.title())
                    if bp not in new_page_tokens:
                        bp_label = f"{bp_display} page"
                        req_id = _resolve_baseline_req_id("pages_or_scope", bp_label, baseline_requirements, used_req_ids, new_counter)
                        removed_items.append(
                            ScopeCheckItem(
                                id=f"scp-rem-page-{bp_idx}",
                                requirement_id=req_id,
                                field="pages_or_scope",
                                field_label=meta.label,
                                classification="changes_existing",
                                change_category="removed_requirement",
                                change_label="Removed",
                                quote=bp_label,
                                quote_span=QuoteSpan(start=0, end=0, source="request", text=bp_label),
                                quote_verified=False,
                                needs_review=True,
                                related_brief_field=bf.label,
                                related_existing_value=bf.value,
                                previous_requirement=bp_label,
                                updated_requirement=None,
                                exact_change=f'Omitted in full replacement scope (needs your review): "{bp_label}"',
                                deliverable_impact=f'Baseline page "{bp_label}" is absent from replacement message.',
                                potential_risks=[
                                    "Unintentional omission in replacement message could drop agreed page deliverable.",
                                ],
                                recommended_action=f'Needs your review: confirm whether to drop "{bp_label}" or restore it.',
                                approval_status="pending_approval",
                                suggested_cost_impact="Estimated impact (estimate): may reduce effort slightly if confirmed removed (estimate).",
                                suggested_timeline_impact="Estimated impact (estimate): may shorten schedule slightly once removal is approved (estimate).",
                                affected_tasks=[f"Confirm removal of {bp_label} with client"],
                                suggested_response=f'Your replacement scope omitted "{bp_label}". Should we keep or remove it?',
                            )
                        )
                continue
            if field not in classified_fields:
                val = (bf.value or "").strip()
                if val:
                    req_id = _resolve_baseline_req_id(field, val, baseline_requirements, used_req_ids, new_counter)
                    removed_items.append(
                        ScopeCheckItem(
                            id=f"scp-rem-{field}",
                            requirement_id=req_id,
                            field=field,  # type: ignore[arg-type]
                            field_label=meta.label,
                            classification="changes_existing",
                            change_category="removed_requirement",
                            change_label="Removed",
                            quote=val,
                            quote_span=QuoteSpan(start=0, end=0, source="request", text=val),
                            quote_verified=False,
                            needs_review=True,
                            related_brief_field=bf.label,
                            related_existing_value=val,
                            previous_requirement=val,
                            updated_requirement=None,
                            exact_change=f'Omitted in full replacement scope (needs your review): "{val}"',
                            deliverable_impact=f'Baseline {meta.label.lower()} ("{val}") is missing from replacement scope.',
                            potential_risks=[
                                "Missing from replacement scope — needs your review before dropping from brief.",
                            ],
                            recommended_action=f'Needs your review: confirm whether "{val}" is intentionally removed.',
                            approval_status="pending_approval",
                            suggested_cost_impact="Estimated impact (estimate): effort/cost may change if removed (estimate).",
                            suggested_timeline_impact="Estimated impact (estimate): milestone schedule may shift if removed (estimate).",
                            affected_tasks=[f"Confirm removal of {meta.label.lower()} ({val})"],
                            suggested_response=f'Your replacement scope omitted {meta.label.lower()} ("{val}"). Should we keep or remove it?',
                        )
                    )
        elif field not in classified_fields:
            val = (bf.value or "").strip()
            if not val:
                continue
            req_id = _resolve_baseline_req_id(field, val, baseline_requirements, used_req_ids, new_counter)
            removed_items.append(
                ScopeCheckItem(
                    id=f"scp-rem-{field}",
                    requirement_id=req_id,
                    field=field,  # type: ignore[arg-type]
                    field_label=meta.label,
                    classification="changes_existing",
                    change_category="removed_requirement",
                    change_label="Removed",
                    quote=val,
                    quote_span=QuoteSpan(start=0, end=0, source="request", text=val),
                    quote_verified=False,
                    needs_review=True,
                    related_brief_field=bf.label,
                    related_existing_value=val,
                    previous_requirement=val,
                    updated_requirement=None,
                    exact_change=f'Omitted in full replacement scope (needs your review): "{val}"',
                    deliverable_impact=f'Baseline {meta.label.lower()} ("{val}") is missing from replacement scope.',
                    potential_risks=[
                        "Missing from replacement scope — needs your review before dropping from brief.",
                    ],
                    recommended_action=f'Needs your review: confirm whether "{val}" is intentionally removed.',
                    approval_status="pending_approval",
                    suggested_cost_impact="Estimated impact (estimate): effort/cost may change if removed (estimate).",
                    suggested_timeline_impact="Estimated impact (estimate): milestone schedule may shift if removed (estimate).",
                    affected_tasks=[f"Confirm removal of {meta.label.lower()} ({val})"],
                    suggested_response=f'Your replacement scope omitted {meta.label.lower()} ("{val}"). Should we keep or remove it?',
                )
            )
    return removed_items


def run_scope_check(payload: ScopeCheckRequest) -> ScopeCheckResponse:
    """Compare a follow-up client message against the current/locked confirmed brief."""
    norm_msg = normalize_text(payload.new_message, max_len=MAX_REPLY_LENGTH)
    if not norm_msg:
        raise ValueError("Please paste a follow-up client message to check against the brief.")

    confirmed_map: Dict[str, BriefField] = {
        bf.field: bf
        for bf in payload.confirmed_brief
        if bf.status == "confirmed" and bf.value and bf.value.strip().lower() != "to be confirmed"
    }

    extracted_items, _ = run_rule_engine_on_source(norm_msg, "reply", "scp")
    baseline_pages_bf = confirmed_map.get("pages_or_scope")
    baseline_named_pages = (
        set(_extract_named_page_tokens(f"{baseline_pages_bf.value} {' '.join(baseline_pages_bf.quotes or [])}"))
        if baseline_pages_bf
        else set()
    )
    # When baseline specifies named pages, promote actioned standalone page mentions (e.g. "Add Blog", "remove Contact")
    # to pages_or_scope deliverables rather than leaving Blog as generic feature or missing Contact without "page".
    if baseline_named_pages:
        for it in extracted_items:
            if it.rule_id == "FEAT_BLOG" and (it.quote or "").strip().lower() == "blog":
                it.field = "pages_or_scope"
                it.category = "deliverable"
                it.field_label = FIELD_META["pages_or_scope"].label
                it.summary = f"Page deliverable: {it.quote}"

    extra_page_re = re.compile(
        r"\b(?:faq|pricing|portfolio|gallery|testimonials|services|team|blog|contact|home|about|projects?|products?)\s+pages?\b",
        re.IGNORECASE,
    )
    action_bare_page_re = re.compile(
        r"\b(?:add|include|keep|remove|drop|cut|omit|delete|without|no\s+longer\s+need)\s+(?:a\s+|an\s+|the\s+)?"
        r"(home|landing|about|services?|pricing|contact|faq|blog|portfolio|projects?|products?|gallery|testimonials?|team|checkout|cart)\b"
        r"(?!\s+(?:form|system|page|pages|account|accounts))",
        re.IGNORECASE,
    )
    extra_idx = 0
    for m in extra_page_re.finditer(norm_msg):
        s, e = m.span()
        if any(it.quote_span and not (e <= it.quote_span.start or it.quote_span.end <= s) for it in extracted_items if it.status != "missing"):
            continue
        extra_idx += 1
        q_txt = norm_msg[s:e]
        prefix = _removal_prefix_window(norm_msg, s)
        suffix = _removal_suffix_window(norm_msg, e)
        neg = bool(_REMOVAL_PREFIX_RE.search(prefix) or _TRAILING_REMOVAL_SUFFIX_RE.search(suffix))
        extracted_items.append(
            ReviewItem(
                id=f"scp-page-{extra_idx}",
                category="deliverable",
                field="pages_or_scope",
                field_label=FIELD_META["pages_or_scope"].label,
                status="unclear" if neg else "confirmed",
                summary=f"Page deliverable addition/removal: {q_txt}",
                quote=q_txt,
                quote_span=QuoteSpan(start=s, end=e, source="reply", text=q_txt),
                detected_by="rules",
                source="rules",
                reason_code="negated" if neg else "explicit",
                negation_detected=neg,
                needs_user_check=neg,
            )
        )
    if baseline_named_pages:
        for m in action_bare_page_re.finditer(norm_msg):
            s, e = m.span(1)
            if any(it.quote_span and not (e <= it.quote_span.start or it.quote_span.end <= s) for it in extracted_items if it.status != "missing"):
                continue
            extra_idx += 1
            q_txt = norm_msg[s:e]
            prefix = _removal_prefix_window(norm_msg, s)
            suffix = _removal_suffix_window(norm_msg, e)
            neg = bool(_REMOVAL_PREFIX_RE.search(prefix) or _TRAILING_REMOVAL_SUFFIX_RE.search(suffix))
            extracted_items.append(
                ReviewItem(
                    id=f"scp-page-{extra_idx}",
                    category="deliverable",
                    field="pages_or_scope",
                    field_label=FIELD_META["pages_or_scope"].label,
                    status="unclear" if neg else "confirmed",
                    summary=f"Page deliverable addition/removal: {q_txt}",
                    quote=q_txt,
                    quote_span=QuoteSpan(start=s, end=e, source="reply", text=q_txt),
                    detected_by="rules",
                    source="rules",
                    reason_code="negated" if neg else "explicit",
                    negation_detected=neg,
                    needs_user_check=neg,
                )
            )
        # Also catch trailing passive removals of named baseline pages without the word "page" (e.g. "Contact is no longer needed")
        for bp in baseline_named_pages:
            bp_rx = re.compile(rf"\b({re.escape(bp)}s?)\b(?=\s+(?:is|are|was|were|can|to)\b)", re.IGNORECASE)
            for m in bp_rx.finditer(norm_msg):
                s, e = m.span(1)
                if any(it.quote_span and not (e <= it.quote_span.start or it.quote_span.end <= s) for it in extracted_items if it.status != "missing"):
                    continue
                suffix = _removal_suffix_window(norm_msg, e)
                if _TRAILING_REMOVAL_SUFFIX_RE.search(suffix):
                    extra_idx += 1
                    q_txt = norm_msg[s:e]
                    extracted_items.append(
                        ReviewItem(
                            id=f"scp-page-{extra_idx}",
                            category="deliverable",
                            field="pages_or_scope",
                            field_label=FIELD_META["pages_or_scope"].label,
                            status="unclear",
                            summary=f"Page deliverable removal: {q_txt}",
                            quote=q_txt,
                            quote_span=QuoteSpan(start=s, end=e, source="reply", text=q_txt),
                            detected_by="rules",
                            source="rules",
                            reason_code="negated",
                            negation_detected=True,
                            needs_user_check=True,
                        )
                    )

    _apply_reply_transitions(norm_msg, extracted_items)

    conflicts_in_reply = detect_conflicts(
        [it for it in extracted_items if it.superseded_by is None]
    )
    if conflicts_in_reply:
        conflict_fields_in_reply = {c.field for c in conflicts_in_reply}
        for it in extracted_items:
            if it.field in conflict_fields_in_reply and it.superseded_by is None:
                it.status = "unclear"
                it.needs_user_check = True
                it.disagreement = True
                it.reason_code = "disagreement"
                it.note = "Contradictory statements within follow-up reply — clarify before updating scope."

    actionable = [
        it
        for it in extracted_items
        if it.status != "missing"
        and not it.is_context
        and it.category != "context"
        and it.quote
        and it.quote_span is not None
        and it.superseded_by is None
    ]

    used_req_ids: set[str] = set()
    new_counter = [0]
    classified: List[ScopeCheckItem] = []
    seen_classified_keys: set[tuple[str, str, str]] = set()
    for it in actionable:
        req_id = _resolve_baseline_req_id(
            it.field,
            it.quote or "",
            payload.baseline_requirements,
            used_req_ids,
            new_counter,
        )
        sc_item = _classify_extracted_item(it, confirmed_map, norm_msg, req_id=req_id)
        dedup_key = (
            sc_item.field,
            sc_item.change_label or sc_item.change_category or "",
            _norm_phrase(sc_item.quote or ""),
        )
        if dedup_key in seen_classified_keys:
            continue
        seen_classified_keys.add(dedup_key)
        classified.append(sc_item)

    if payload.reply_mode == "replace" and confirmed_map:
        classified.extend(
            _find_missing_baseline_removals_for_replace(
                confirmed_map,
                classified,
                payload.baseline_requirements,
                used_req_ids,
                new_counter,
            )
        )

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
            tag = f'"{c.quote}"' if c.quote_verified else "omitted from replacement"
            lines.append(f"- [{c.field_label} ({tag})] {c.suggested_response}")
        suggested_reply = "\n".join(lines)
        parts = []
        if new_cnt:
            parts.append(f"{new_cnt} added")
        if chg_cnt:
            parts.append(f"{chg_cnt} modified")
        if rem_cnt:
            parts.append(f"{rem_cnt} removed")
        if unc_cnt:
            parts.append(f"{unc_cnt} unclear")
        if in_scope_cnt:
            parts.append(f"{in_scope_cnt} unchanged")
        mode_lbl = "Replaces full scope" if payload.reply_mode == "replace" else "Adds to original"
        impact_summary = f"Change summary ({payload.brief_version or 'baseline'} · {mode_lbl}): {', '.join(parts)}."

    scope_expansion = new_cnt > 0 or chg_cnt > 0 or rem_cnt > 0
    clar_qs: List[str] = []
    for c in classified:
        if c.change_category == "new_requirement":
            clar_qs.append(
                f'For {c.field_label} ("{c.quote}"), should we approve as an add-on, swap an existing item, or move to Phase 2?'
            )
        elif c.change_category == "modified_requirement":
            clar_qs.append(
                f'Please confirm changing {c.field_label} from "{c.previous_requirement}" to "{c.updated_requirement}", along with any timeline/budget impact (estimate).'
            )
        elif c.change_category == "removed_requirement":
            clar_qs.append(
                f'Please confirm whether "{c.previous_requirement or c.quote}" should be permanently removed from the approved scope.'
            )
        elif c.change_category == "unclear_change":
            clar_qs.append(
                f'Could you clarify exact scope/details for "{c.quote}" ({c.field_label}) before approval?'
            )

    return ScopeCheckResponse(
        normalized_message=norm_msg,
        brief_version=payload.brief_version,
        reply_mode=payload.reply_mode,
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
