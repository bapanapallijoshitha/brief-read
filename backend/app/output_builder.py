from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
from .conflict_detector import _extract_page_count
from .lexicon import (
    ALL_BRIEF_FIELDS_ORDER,
    CORE_FIELDS_ORDER,
    FIELD_META,
    RED_FLAG_LEXICON,
    VAGUE_LEXICON,
)
from .schemas import (
    BriefField,
    ChecklistItem,
    ConflictItem,
    FieldName,
    ItemStatus,
    QuestionItem,
    QuestionTemplateParts,
    QuoteSpan,
    ReadinessBreakdownItem,
    ReadinessScore,
    RedFlag,
    ReplyDiffRow,
    ReviewItem,
    SpamReport,
)

_PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
_NEGATION_PREFIX_RE = re.compile(
    r"^(?:do\s+not\s+need|don't\s+need|do\s+not\s+want|don't\s+want|will\s+not\s+need|won't\s+need|no\s+need\s+for|without|exclude|skip|never|neither|not|no|nahi|nhi|naa|vaddu|vaddhu|oddu)\b[\s:,-]*",
    re.IGNORECASE,
)
_NEGATION_LEFTOVER_RE = re.compile(
    r"^(?:sure\s+(?:whether|if)|whether|if)\b[\s:,-]*",
    re.IGNORECASE,
)
_NEGATION_SUFFIX_RE = re.compile(r"\s+\b(?:needed|required|now|yet)\b\s*$", re.IGNORECASE)
_SINGLE_PAGE_RE = re.compile(r"\bsingle[- ]page\b", re.IGNORECASE)
_UNCERTAINTY_CUE_CHECK_RE = re.compile(
    r"\b(?:not\s+(?:yet\s+)?(?:sure|certain|decided)|unsure|don't\s+know|haven't\s+decided|undecided|still\s+(?:deciding|unsure)|yet)\b",
    re.IGNORECASE,
)


def _extract_negation_subject(quote: str) -> str:
    """Strip negation cue words to recover the subject noun phrase; fallback to full quote if empty."""
    cleaned = _NEGATION_PREFIX_RE.sub("", quote.strip()).strip()
    cleaned = _NEGATION_LEFTOVER_RE.sub("", cleaned).strip()
    cleaned = _NEGATION_SUFFIX_RE.sub("", cleaned).strip(" .,;:-")
    if not cleaned:
        return quote.strip()
    return cleaned


def _hedged_question_text(quote: str, cue_word: Optional[str]) -> str:
    """Generate a grammatical clarification question for undecided or possible future scope."""
    cue = (cue_word or "").strip()
    if cue and _UNCERTAINTY_CUE_CHECK_RE.search(cue):
        return (
            f'You noted that "{quote}" is still undecided — '
            f"should {quote} be included in v1, kept optional, or left out?"
        )
    return (
        f'You mentioned "{quote}" as tentative or future scope — '
        f"should {quote} be included in v1 or deferred to a later phase?"
    )


def _extract_single_vs_n_pages(quote_a: str, quote_b: str) -> Optional[int]:
    """Return N if one quote is 'single-page' and the other specifies N pages."""
    a_single = bool(_SINGLE_PAGE_RE.search(quote_a))
    b_single = bool(_SINGLE_PAGE_RE.search(quote_b))
    if a_single and not b_single:
        parsed = _extract_page_count(quote_b)
        return parsed[0] if parsed and parsed[1] == "page" else None
    if b_single and not a_single:
        parsed = _extract_page_count(quote_a)
        return parsed[0] if parsed and parsed[1] == "page" else None
    return None


def _q_spans_overlap(a: QuoteSpan, b: QuoteSpan) -> bool:
    return a.source == b.source and not (a.end <= b.start or b.end <= a.start)


def _tailored_vague_question(quote: str, field: FieldName, rule_id: Optional[str] = None) -> str:
    if rule_id:
        for rule in VAGUE_LEXICON:
            if rule.rule_id == rule_id:
                return rule.question_tpl.format(quote=quote)
    for rule in VAGUE_LEXICON:
        if rule.field == field and re.search(rule.pattern, quote, re.IGNORECASE):
            return rule.question_tpl.format(quote=quote)
    meta = FIELD_META[field]
    return f"You mentioned \"{quote}\" for {meta.label.lower()} — could you clarify the exact requirement?"


def _clean_confirmed_display(item: ReviewItem) -> str:
    quote = (item.quote or "").strip()
    if quote:
        return quote
    return item.summary


_FIELD_NEED_TEMPLATE: Dict[str, str] = {
    "visual_style": "Needs a reference example.",
    "budget": "Needs a budget range.",
    "revisions": "Needs a round cap.",
    "deadline": "Needs a target date.",
    "pages_or_scope": "Needs exact counts or deliverable names.",
    "features": "Needs specific required features.",
    "content_owner": "Needs clear content ownership.",
    "definition_of_done": "Needs acceptance criteria.",
    "project_type": "Needs exact deliverable format.",
    "platform_or_stack": "Needs platform or tech preferences.",
    "hosting_or_deployment": "Needs hosting or handoff target.",
    "integrations": "Needs specific integration details.",
}

_FIELD_SECTION_MAP: Dict[str, str] = {
    "about_client": "about_client",
    "target_audience": "about_client",
    "project_type": "scope",
    "pages_or_scope": "scope",
    "platform_or_stack": "scope",
    "hosting_or_deployment": "scope",
    "features": "features",
    "integrations": "features",
    "visual_style": "visual_style",
    "deadline": "timeline",
    "budget": "budget",
    "content_owner": "responsibilities",
    "revisions": "terms",
    "definition_of_done": "terms",
}


def build_brief(items: List[ReviewItem]) -> List[BriefField]:
    """Build the draft brief strictly from verified confirmed items. Unresolved fields store empty values with optional client hints."""
    confirmed_by_field: Dict[str, List[ReviewItem]] = {}
    unclear_by_field: Dict[str, List[ReviewItem]] = {}
    assumption_by_field: Dict[str, List[ReviewItem]] = {}
    for it in items:
        if it.superseded_by is not None or it.resolved_by_reply:
            continue
        if (
            it.display_status != "needs_check"
            and (it.status == "confirmed" or it.is_context)
            and not it.negation_detected
            and it.quote_verified
        ):
            confirmed_by_field.setdefault(it.field, []).append(it)
        elif it.status == "assumption":
            assumption_by_field.setdefault(it.field, []).append(it)
        elif it.status == "unclear" and not it.is_context:
            unclear_by_field.setdefault(it.field, []).append(it)

    distinct_deliverables = {
        it.deliverable_group
        for it in items
        if it.field == "project_type" and it.deliverable_group and it.status == "confirmed" and not it.negation_detected
    }
    multi_deliverable = len(distinct_deliverables) >= 2

    brief: List[BriefField] = []
    for field_name in ALL_BRIEF_FIELDS_ORDER:
        meta = FIELD_META[field_name]
        matched = confirmed_by_field.get(field_name, [])
        # Keep core fields always visible; optional fields appear if confirmed
        if not matched and field_name not in CORE_FIELDS_ORDER:
            continue

        section = _FIELD_SECTION_MAP.get(field_name, "scope")
        if matched:
            # For multi-turn messages from the same speaker on single-value fields, keep the newest turn in the brief
            if field_name in ("pages_or_scope", "deadline", "budget", "revisions", "content_owner") and len(matched) > 1:
                latest_by_speaker_group: Dict[Tuple[str, str], ReviewItem] = {}
                ordered_matched: List[ReviewItem] = []
                for m in matched:
                    sp_key = (m.speaker or "").strip().lower()
                    grp_key = (m.deliverable_group or "").strip().lower()
                    if sp_key and (m.turn_index is not None):
                        k = (sp_key, grp_key)
                        prev = latest_by_speaker_group.get(k)
                        if prev is None or (m.turn_index or 0) >= (prev.turn_index or 0):
                            latest_by_speaker_group[k] = m
                    else:
                        ordered_matched.append(m)
                if latest_by_speaker_group:
                    matched = list(latest_by_speaker_group.values()) + ordered_matched

            seen_vals: List[str] = []
            quotes: List[str] = []
            norm_displays: List[str] = []
            for m in matched:
                val = _clean_confirmed_display(m)
                if multi_deliverable and m.deliverable_group and field_name != "project_type":
                    val = f"[{m.deliverable_group}] {val}"
                if val.lower() not in {v.lower() for v in seen_vals}:
                    seen_vals.append(val)
                if m.quote:
                    quotes.append(m.quote)
                if m.normalized_display and m.normalized_display not in norm_displays:
                    norm_displays.append(m.normalized_display)
            brief.append(
                BriefField(
                    field=field_name,
                    label=meta.brief_label,
                    value="; ".join(seen_vals),
                    status="confirmed",
                    quotes=quotes,
                    normalized_display="; ".join(norm_displays) if norm_displays else None,
                    section=section,
                    edited_by_user=any(m.detected_by == "user" or m.source == "user" for m in matched),
                )
            )
        else:
            u_list = unclear_by_field.get(field_name, [])
            a_list = assumption_by_field.get(field_name, [])
            u_quote = next((u.quote for u in u_list if u.quote and u.quote_verified), None)
            if u_quote:
                u_hint = f'Client said "{u_quote}". {_FIELD_NEED_TEMPLATE.get(field_name, "Needs clarification.")}'
            elif a_list:
                u_hint = "Assumption flagged (quote not verified) — confirm with client."
            else:
                u_hint = None
            brief.append(
                BriefField(
                    field=field_name,
                    label=meta.brief_label,
                    value="",
                    status="to_be_confirmed",
                    quotes=[u.quote for u in u_list if u.quote and u.quote_verified],
                    unclear_hint=u_hint,
                    unclear_quote=u_quote,
                    section=section,
                )
            )
    return brief


def build_checklist(items: List[ReviewItem]) -> Tuple[List[ChecklistItem], List[ChecklistItem]]:
    """Build confirmed deliverable/feature checklist and still-to-confirm items."""
    confirmed: List[ChecklistItem] = []
    to_confirm: List[ChecklistItem] = []
    seen_confirmed_quotes: set[str] = set()
    fields_with_confirmed: set[FieldName] = set()

    for it in items:
        if it.is_context or it.category == "context" or it.superseded_by is not None or it.resolved_by_reply:
            continue
        if it.status == "confirmed" and not it.negation_detected and it.display_status != "needs_check":
            fields_with_confirmed.add(it.field)
            if it.category in ("deliverable", "feature", "constraint", "date", "responsibility", "budget"):
                q = (it.quote or it.summary).strip()
                key = f"{it.field}:{q.lower()}"
                if key not in seen_confirmed_quotes:
                    seen_confirmed_quotes.add(key)
                    confirmed.append(
                        ChecklistItem(
                            id=f"chk-{it.id}",
                            text=f"{it.field_label}: {q}",
                            checked=False,
                            quote=it.quote,
                            source=it.quote_span.source if it.quote_span else None,
                            status="confirmed",
                            field=it.field,
                            reason="Verified from client request",
                            impact=FIELD_META[it.field].priority,  # type: ignore[arg-type]
                        )
                    )

    # Anything unclear, assumption, or missing in core fields belongs in still-to-confirm
    seen_pending: set[FieldName] = set()
    for it in items:
        if it.is_context or it.category == "context" or it.superseded_by is not None or it.resolved_by_reply:
            continue
        if it.status in ("unclear", "assumption", "missing") or it.display_status == "needs_check":
            if it.field in fields_with_confirmed and it.status in ("unclear", "assumption") and not it.negation_detected and it.display_status != "needs_check":
                # Confirmed in reply or elsewhere in request
                continue
            if it.field not in seen_pending:
                seen_pending.add(it.field)
                meta = FIELD_META[it.field]
                short_need = _FIELD_NEED_TEMPLATE.get(it.field, meta.missing_reason)
                safe_quote = it.quote if (it.quote and it.quote_verified) else None
                if it.status == "assumption":
                    detail = " (assumption — quote not verified)"
                    reason_txt = "Unverified assumption (quote not verified) — confirm with client."
                elif safe_quote:
                    detail = f' (clarify "{safe_quote}")'
                    reason_txt = f'Client said "{safe_quote}". {short_need}'
                else:
                    detail = ""
                    reason_txt = meta.missing_reason
                to_confirm.append(
                    ChecklistItem(
                        id=f"tbc-{it.field}",
                        text=f"{meta.checklist_to_confirm}{detail}",
                        checked=False,
                        quote=safe_quote,
                        source=it.quote_span.source if it.quote_span else None,
                        status="to_confirm",
                        field=it.field,
                        reason=reason_txt,
                        impact=meta.priority,  # type: ignore[arg-type]
                    )
                )

    return confirmed, to_confirm


def _detect_project_kind(items: List[ReviewItem]) -> Tuple[str, bool]:
    """Return ('app'|'website'|'logo'|'content'|'general', has_pet_walker_context)."""
    joined_types = " ".join(
        (it.quote or it.summary or "").lower()
        for it in items
        if it.field == "project_type" and it.superseded_by is None and not it.resolved_by_reply and not it.negation_detected
    )
    ctx_text = " ".join(
        (it.quote or "").lower()
        for it in items
        if (it.is_context or it.field == "about_client") and it.quote
    )
    is_pet_walkers = "pet walker" in ctx_text or "dog walker" in ctx_text
    if any(k in joined_types for k in ("mobile app", "ios app", "android app", "web app", "saas", "flutter", "react native")):
        return "app", is_pet_walkers
    if any(k in joined_types for k in ("website", "site", "landing page", "e-commerce", "shopify", "store", "portal")):
        return "website", is_pet_walkers
    if any(k in joined_types for k in ("logo", "brand", "ui/ux", "figma", "design")):
        return "logo", is_pet_walkers
    if any(k in joined_types for k in ("copy", "blog", "article", "content", "newsletter")):
        return "content", is_pet_walkers
    return "general", is_pet_walkers


def _project_tailored_missing_question(field: FieldName, project_kind: str, is_pet_walkers: bool) -> str:
    if project_kind == "app":
        roles_ex = "owner and walker" if is_pet_walkers else "customer and service provider"
        if field == "pages_or_scope":
            return f"How many screens do you need, which user roles ({roles_ex}), platforms (iOS and Android), and backend are required?"
        if field == "features":
            return "Which core features are needed in v1 (user accounts, booking, live tracking, payments, or ratings)?"
        if field == "platform_or_stack":
            return "Should the mobile app target iOS, Android, or both, and do you need a web backend/admin panel?"
    elif project_kind == "website":
        if field == "pages_or_scope":
            return "How many website pages do you need, and do you need a CMS (e.g. WordPress) or hosting setup?"
        if field == "features":
            return "Which features must the website include (such as a contact form, CMS blog, booking, or payments)?"
    elif project_kind == "logo":
        if field == "pages_or_scope":
            return "How many logo concepts do you need, what file formats (SVG, PNG, PDF), and where will the brand be used?"
    elif project_kind == "content":
        if field == "pages_or_scope":
            return "What word count per piece, tone of voice, and number of revision rounds do you need?"
    return FIELD_META[field].missing_question


def _red_flag_question_text(rf: RedFlag) -> str:
    low = rf.phrase.lower()
    if "uber" in low:
        return "Which parts of Uber should we match: booking, payments, tracking, ratings?"
    for rule in RED_FLAG_LEXICON:
        if rule.rule_id == rf.rule_id or re.search(rule.pattern, rf.phrase, re.IGNORECASE):
            if rule.question_tpl:
                return rule.question_tpl.format(quote=rf.phrase)
    return f'You mentioned "{rf.phrase}" — can we define concrete boundaries around this before starting?'


def build_questions(
    items: List[ReviewItem],
    conflicts: List[ConflictItem],
    previous_questions: Optional[List[QuestionItem]] = None,
    red_flags: Optional[List[RedFlag]] = None,
) -> Tuple[List[QuestionItem], List[QuestionItem]]:
    """Generate deduplicated, prioritised client questions from conflicts, corrections, red flags, unclear and missing items."""
    active_items = [it for it in items if it.superseded_by is None and not it.resolved_by_reply]
    confirmed_fields = {
        it.field
        for it in active_items
        if it.status == "confirmed" and not it.negation_detected and it.display_status != "needs_check"
    }
    project_kind, is_pet_walkers = _detect_project_kind(active_items)

    # Candidate tuple: (dedup_priority, is_red_flag_tier, QuestionItem, list_of_spans, quote_fragments)
    # Dedup priority: conflict(0) > negation(1) > red_flag(1) > vague_term(2) > missing(3) > ambiguous_correction(4)
    candidates: List[Tuple[int, bool, QuestionItem, List[QuoteSpan], List[str]]] = []

    # 1. Conflict questions always rank first (High priority)
    conflict_fields: set[FieldName] = set()
    for c in conflicts:
        conflict_fields.add(c.field)
        n_pages = _extract_single_vs_n_pages(c.quote_a, c.quote_b) if c.field == "pages_or_scope" else None
        if n_pages is not None:
            q_text = (
                f'You mentioned "{c.quote_a}" and "{c.quote_b}". '
                f"Do you mean one scrolling page with {n_pages} sections, or {n_pages} separate pages?"
            )
        else:
            q_text = (
                f'We noticed two different details for {c.field_label.lower()}: '
                f'"{c.quote_a}" and "{c.quote_b}". Which one should we follow?'
            )
        q_obj = QuestionItem(
            id=f"q-{c.id}",
            field=c.field,
            field_label=c.field_label,
            priority="high",
            rank=0,
            question=q_text,
            reason=c.summary,
            basis_quote=f"{c.quote_a} / {c.quote_b}",
        )
        candidates.append((0, False, q_obj, [c.span_a, c.span_b], [c.quote_a, c.quote_b]))

    # 2. Ambiguous correction confirmation & unclear items
    seen_non_neg_fields: set[FieldName] = set(conflict_fields)
    seen_rule_keys: set[Tuple[str, str]] = set()
    unclear_items = [it for it in active_items if it.status == "unclear" and not it.is_context]
    missing_items = [it for it in active_items if it.status in ("missing", "assumption") and not it.is_context]

    for it in unclear_items:
        is_explicit_hedged = it.reason_code == "hedged"
        is_perf_vague = it.rule_id == "VAGUE_PERFORMANCE"
        # Skip non-negated vague question if field already explicitly confirmed elsewhere,
        # except for explicitly hedged items (e.g. undecided or possible future features) and performance criteria.
        if (
            it.field in confirmed_fields
            and not it.negation_detected
            and not it.disagreement
            and not it.ambiguous_correction
            and not is_explicit_hedged
            and not is_perf_vague
        ):
            continue
        if (
            it.field in seen_non_neg_fields
            and not it.negation_detected
            and not it.ambiguous_correction
            and not is_explicit_hedged
            and not is_perf_vague
        ):
            continue
        if is_perf_vague and (it.field, "VAGUE_PERFORMANCE") in seen_rule_keys:
            continue
        if it.rule_id:
            seen_rule_keys.add((it.field, it.rule_id))
        if not it.negation_detected and not it.ambiguous_correction and not is_explicit_hedged:
            seen_non_neg_fields.add(it.field)
        meta = FIELD_META[it.field]

        overlaps_rf = bool(
            red_flags
            and it.quote_span
            and any(_q_spans_overlap(it.quote_span, rf.quote_span) for rf in red_flags)
        )

        if it.ambiguous_correction and it.quote:
            prio_kind = 4
            q_prio = "low"
            q_id = f"q-corr-{it.id}"
            q_text = f"Just to confirm, you now want {it.quote}, correct?"
        elif it.negation_detected and it.quote:
            prio_kind = 1
            q_prio = "high"
            q_id = f"q-{it.id}"
            subject = _extract_negation_subject(it.quote)
            q_text = f'You said "{it.quote}". Should {subject} be left out of this project completely?'
        elif is_explicit_hedged and it.quote:
            prio_kind = 1 if overlaps_rf else 2
            q_prio = "high" if overlaps_rf else meta.priority
            q_id = f"q-{it.id}"
            q_text = _hedged_question_text(it.quote, it.cue_word)
        elif it.quote:
            prio_kind = 1 if overlaps_rf else 2
            q_prio = "high" if overlaps_rf else meta.priority
            q_id = f"q-{it.id}"
            q_quote = it.quote
            extra_perf_spans: List[QuoteSpan] = []
            extra_perf_frags: List[str] = []
            if is_perf_vague:
                perf_peers = [
                    p
                    for p in unclear_items
                    if p.rule_id == "VAGUE_PERFORMANCE" and p.quote and p.id != it.id
                ]
                if perf_peers:
                    perf_quotes = [it.quote]
                    for peer in perf_peers:
                        if peer.quote and peer.quote.lower() not in {pq.lower() for pq in perf_quotes}:
                            perf_quotes.append(peer.quote)
                            extra_perf_frags.append(peer.quote)
                        if peer.quote_span:
                            extra_perf_spans.append(peer.quote_span)
                    if len(perf_quotes) > 1:
                        q_quote = " and ".join(f'"{pq}"' for pq in perf_quotes)
                        q_text = (
                            f"Your brief mentions performance goals ({q_quote}) — "
                            "how many peak concurrent users should the site support, "
                            "and what target page-load or response time (in seconds) is required?"
                        )
                    else:
                        q_text = _tailored_vague_question(f'"{q_quote}"', it.field, it.rule_id)
                else:
                    q_text = _tailored_vague_question(f'"{q_quote}"', it.field, it.rule_id)
            elif it.field == "visual_style":
                style_peers = [
                    p
                    for p in unclear_items
                    if p.field == "visual_style" and p.quote and p.id != it.id and not p.negation_detected
                ]
                if style_peers:
                    style_quotes = [it.quote]
                    for sp in style_peers[:2]:
                        if sp.quote and sp.quote.lower() not in {sq.lower() for sq in style_quotes}:
                            style_quotes.append(sp.quote)
                    if len(style_quotes) > 1:
                        joined_styles = " / ".join(style_quotes)
                        q_text = f'Could you share 1 or 2 examples that show what "{joined_styles}" means visually for your brand?'
                    else:
                        q_text = _tailored_vague_question(q_quote, it.field, it.rule_id)
                else:
                    q_text = _tailored_vague_question(q_quote, it.field, it.rule_id)
            else:
                q_text = _tailored_vague_question(q_quote, it.field, it.rule_id)
        else:
            prio_kind = 2
            q_prio = meta.priority
            q_id = f"q-{it.id}"
            q_text = _project_tailored_missing_question(it.field, project_kind, is_pet_walkers)

        q_obj = QuestionItem(
            id=q_id,
            field=it.field,
            field_label=meta.label,
            priority=q_prio,  # type: ignore[arg-type]
            rank=0,
            question=q_text,
            reason=it.note or f'Unclear wording: "{it.quote}"',
            basis_quote=it.quote,
        )
        spans = ([it.quote_span] if it.quote_span else []) + (extra_perf_spans if not it.ambiguous_correction and not it.negation_detected and not is_explicit_hedged and it.quote else [])
        frags = ([it.quote] if it.quote else []) + (extra_perf_frags if not it.ambiguous_correction and not it.negation_detected and not is_explicit_hedged and it.quote else [])
        candidates.append((prio_kind, overlaps_rf, q_obj, spans, frags))

    # 2b. Red-flag questions (never low impact; deduplicated against overlapping spans below)
    for rf_idx, rf in enumerate(red_flags or [], start=1):
        rf_field: FieldName = rf.field or "features"
        meta = FIELD_META[rf_field]
        q_obj = QuestionItem(
            id=f"q-rf-{rf_idx}",
            field=rf_field,
            field_label=meta.label,
            priority="high",
            rank=0,
            question=_red_flag_question_text(rf),
            reason=rf.reason,
            basis_quote=rf.phrase,
        )
        candidates.append((1, True, q_obj, [rf.quote_span], [rf.phrase]))

    # 3. Missing items (use project-type tailored wording)
    covered_fields = set(conflict_fields) | seen_non_neg_fields | confirmed_fields
    for it in missing_items:
        if it.field in covered_fields:
            continue
        covered_fields.add(it.field)
        meta = FIELD_META[it.field]
        q_obj = QuestionItem(
            id=f"q-missing-{it.field}",
            field=it.field,
            field_label=meta.label,
            priority=meta.priority,  # type: ignore[arg-type]
            rank=0,
            question=_project_tailored_missing_question(it.field, project_kind, is_pet_walkers),
            reason=meta.missing_reason,
            basis_quote=None,
        )
        candidates.append((3, False, q_obj, [], []))

    # Deduplicate overlapping quote spans keeping conflict > negation/red_flag > vague > missing
    candidates.sort(key=lambda entry: (entry[0], 0 if not entry[1] else 1))
    kept: List[Tuple[int, bool, QuestionItem, List[QuoteSpan], List[str]]] = []
    for prio_kind, is_rf, q_obj, spans, frags in candidates:
        merged_into = None
        if spans:
            for existing in kept:
                if any(_q_spans_overlap(s_new, s_old) for s_new in spans for s_old in existing[3]):
                    merged_into = existing
                    break
        if merged_into is not None:
            _p, existing_rf, kept_q, kept_spans, kept_frags = merged_into
            if is_rf and not existing_rf:
                merged_into_idx = kept.index(merged_into)
                kept[merged_into_idx] = (min(_p, 1), True, kept_q, kept_spans, kept_frags)
                kept_q.priority = "high"
            for s in spans:
                if not any(_q_spans_overlap(s, ks) for ks in kept_spans):
                    kept_spans.append(s)
            for f in frags:
                if f and f.lower() not in {kf.lower() for kf in kept_frags}:
                    kept_frags.append(f)
            if kept_frags:
                kept_q.basis_quote = " / ".join(kept_frags)
                if q_obj.reason and q_obj.reason not in kept_q.reason:
                    kept_q.reason = f"{kept_q.reason} (Merged: {q_obj.reason})"
        else:
            kept.append((prio_kind, is_rf, q_obj, list(spans), list(frags)))

    red_flag_q_ids = {entry[2].id for entry in kept if entry[1]}
    questions = [entry[2] for entry in kept]

    # Order: conflicts & corrections (0) > red-flag questions (1) > high/medium/low field order (2)
    question_field_order = [
        "pages_or_scope",
        "deadline",
        "content_owner",
        "budget",
        "project_type",
        "features",
        "visual_style",
        "revisions",
        "definition_of_done",
    ]
    field_rank = {f: idx for idx, f in enumerate(question_field_order)}

    def _tier(q: QuestionItem) -> int:
        if q.id.startswith("q-conflict") or q.id.startswith("q-corr"):
            return 0
        if q.id in red_flag_q_ids:
            return 1
        return 2

    questions.sort(
        key=lambda q: (
            _PRIORITY_ORDER.get(q.priority, 2),
            _tier(q),
            field_rank.get(q.field, 99),
        )
    )
    for idx, q in enumerate(questions, start=1):
        q.rank = idx

    # Link every RedFlag to its corresponding active question ID
    for rf in red_flags or []:
        linked_id = next(
            (
                entry[2].id
                for entry in kept
                if any(_q_spans_overlap(rf.quote_span, ks) for ks in entry[3])
            ),
            None,
        )
        rf.related_question_id = linked_id

    # Track previously asked questions that are now resolved, citing the answering quote & source
    resolved_questions: List[QuestionItem] = []
    if previous_questions:
        active_fields = {q.field for q in questions}
        for prev_q in previous_questions:
            if prev_q.field not in active_fields:
                answering_item = next(
                    (
                        it
                        for it in reversed(active_items)
                        if it.field == prev_q.field
                        and it.status == "confirmed"
                        and it.quote
                    ),
                    None,
                )
                resolved_copy = prev_q.model_copy(
                    update={
                        "answered_by_reply": True,
                        "resolved_quote": answering_item.quote if answering_item else None,
                        "resolved_source": (
                            answering_item.quote_span.source
                            if answering_item and answering_item.quote_span
                            else None
                        ),
                    }
                )
                resolved_questions.append(resolved_copy)

    from .intelligence import enrich_questions_2_0

    enrich_questions_2_0(questions)
    return questions, resolved_questions


def compute_readiness_score(
    items: List[ReviewItem],
    conflicts: List[ConflictItem],
    red_flags: List[RedFlag],
    previous_score: Optional[int] = None,
    has_replies: bool = False,
    reply_diff: Optional[List[ReplyDiffRow]] = None,
    spam_report: Optional[SpamReport] = None,
) -> ReadinessScore:
    """Compute transparent 0-100 intake readiness score from core decision statuses and penalties."""
    status_by_field: Dict[FieldName, ItemStatus] = {}
    for it in items:
        if it.is_context or it.category == "context" or it.superseded_by is not None or it.resolved_by_reply:
            continue
        effective_status: ItemStatus = (
            "unclear" if it.display_status == "needs_check" else it.status
        )
        cur = status_by_field.get(it.field)
        if it.status == "confirmed" and not it.negation_detected:
            status_by_field[it.field] = "confirmed"
        elif effective_status == "unclear" and cur != "confirmed":
            status_by_field[it.field] = "unclear"
        elif effective_status == "assumption" and cur not in ("confirmed", "unclear"):
            status_by_field[it.field] = "assumption"
        elif cur is None:
            status_by_field[it.field] = effective_status

    breakdown: List[ReadinessBreakdownItem] = []
    raw_earned = 0.0
    for field_name in CORE_FIELDS_ORDER:
        meta = FIELD_META[field_name]
        st = status_by_field.get(field_name, "missing")
        factor = (
            1.0
            if st == "confirmed"
            else 0.4
            if st == "unclear"
            else 0.2
            if st == "assumption"
            else 0.0
        )
        earned = round(meta.weight * factor, 1)
        raw_earned += earned
        breakdown.append(
            ReadinessBreakdownItem(
                field=field_name,
                label=meta.label,
                weight=meta.weight,
                earned=earned,
                status=st,
            )
        )

    penalties: List[str] = []
    penalty_pts = 0
    if conflicts:
        c_pen = len(conflicts) * 8
        penalty_pts += c_pen
        penalties.append(f"-{c_pen} pts ({len(conflicts)} unresolved conflict{'s' if len(conflicts) > 1 else ''})")
        breakdown.append(
            ReadinessBreakdownItem(
                field="conflicts",
                label=f"Conflicts: -{c_pen}",
                weight=0,
                earned=-float(c_pen),
                status="unclear",
            )
        )
    if red_flags:
        r_pen = len(red_flags) * 3
        penalty_pts += r_pen
        phrases_list = ", ".join(rf.phrase for rf in red_flags)
        penalties.append(f"-{r_pen}: {phrases_list}")
        breakdown.append(
            ReadinessBreakdownItem(
                field="red_flags",
                label=f"Red flags ({phrases_list})",
                weight=0,
                earned=-float(r_pen),
                status="unclear",
            )
        )
    if spam_report and spam_report.risk_level != "none":
        s_pen = 15 if spam_report.risk_level == "high" else 6
        penalty_pts += s_pen
        s_phrases = ", ".join(sig.quote for sig in spam_report.signals[:3])
        penalties.append(f"-{s_pen}: Spam/scam risk ({s_phrases})")
        breakdown.append(
            ReadinessBreakdownItem(
                field="spam_risk",
                label=f"Spam / scam check ({s_phrases})",
                weight=0,
                earned=-float(s_pen),
                status="unclear",
            )
        )

    final_score = max(0, min(100, round(raw_earned - penalty_pts)))

    score_delta: Optional[int] = None
    delta_summary: Optional[str] = None
    delta_reasons: List[str] = []

    if has_replies and previous_score is not None:
        new_reply_flags = [
            rf for rf in red_flags if rf.quote_span and rf.quote_span.source != "request"
        ]
        new_reply_conflicts = [
            c
            for c in conflicts
            if c.span_a.source != "request" and c.span_b.source != "request"
        ]
        if not new_reply_flags and not new_reply_conflicts:
            final_score = max(previous_score, final_score)

        score_delta = final_score - previous_score
        short_names: Dict[str, str] = {
            "project_type": "project type",
            "pages_or_scope": "pages",
            "features": "features",
            "deadline": "deadline",
            "content_owner": "content owner",
            "budget": "budget",
            "visual_style": "visual style",
            "revisions": "revisions",
            "definition_of_done": "definition of done",
            "platform_or_stack": "platform",
        }
        resolved_names = [
            short_names.get(r.field, r.field_label.lower())
            for r in (reply_diff or [])
            if r.changed and r.new_status == "confirmed" and r.previous_status in ("missing", "unclear")
        ]
        updated_names = [
            short_names.get(r.field, r.field_label.lower())
            for r in (reply_diff or [])
            if r.changed and not (r.new_status == "confirmed" and r.previous_status in ("missing", "unclear"))
        ]
        for nm in resolved_names:
            delta_reasons.append(f"{nm} resolved")
        for nm in updated_names:
            delta_reasons.append(f"{nm} updated")
        for rf in new_reply_flags:
            delta_reasons.append(f"new red flag \"{rf.phrase}\" (-3 pts)")
        for c in new_reply_conflicts:
            delta_reasons.append(f"new conflict in {c.field_label.lower()} (-8 pts)")

        sign = "+" if score_delta >= 0 else ""
        if resolved_names and score_delta > 0:
            delta_summary = f"{sign}{score_delta}: {', '.join(resolved_names)} resolved"
        elif delta_reasons:
            delta_summary = f"{sign}{score_delta}: {'; '.join(delta_reasons)}"
        else:
            delta_summary = f"{sign}{score_delta}: no score change"

    if final_score >= 80:
        grade = "More details confirmed"
    elif final_score >= 50:
        grade = "Clarification recommended"
    else:
        grade = "Significant details unresolved"

    formula = (
        "Sum of 9 core decisions (Confirmed = 100% weight, Unclear = 40%, Assumption = 20%, Missing = 0%), "
        "minus 8 pts per conflict and 3 pts per red flag."
    )

    from .intelligence import compute_quality_categories

    quality_cats, miss_sum, uncl_sum, q_suggestions = compute_quality_categories(items, conflicts)

    return ReadinessScore(
        score=final_score,
        max_score=100,
        grade_label=grade,
        formula_summary=formula,
        penalties=penalties,
        breakdown=breakdown,
        quality_categories=quality_cats,
        missing_summary=miss_sum,
        unclear_summary=uncl_sum,
        suggestions=q_suggestions,
        previous_score=previous_score,
        score_delta=score_delta,
        delta_summary=delta_summary,
        delta_reasons=delta_reasons,
    )


def build_reply_diff(
    new_items: List[ReviewItem],
    prev_items: List[ReviewItem],
) -> List[ReplyDiffRow]:
    """Build a per-field before/after comparison table for reply-to-update."""
    def _best(items_list: List[ReviewItem]) -> Dict[FieldName, ReviewItem]:
        best_map: Dict[FieldName, ReviewItem] = {}
        for it in items_list:
            if it.is_context or it.category == "context" or it.superseded_by is not None or it.resolved_by_reply:
                continue
            cur = best_map.get(it.field)
            if it.status == "confirmed" and not it.negation_detected:
                # Prefer newer reply item over older request item when both confirmed
                if cur is None or cur.status != "confirmed" or (
                    it.quote_span and it.quote_span.source != "request"
                ):
                    best_map[it.field] = it
            elif it.status == "unclear":
                if cur is None or cur.status in ("missing", "assumption"):
                    best_map[it.field] = it
            elif it.status == "assumption":
                if cur is None or cur.status == "missing":
                    best_map[it.field] = it
            elif cur is None:
                best_map[it.field] = it
        return best_map

    prev_best = _best(prev_items)
    new_best = _best(new_items)

    rows: List[ReplyDiffRow] = []
    seen_fields: List[FieldName] = list(CORE_FIELDS_ORDER)
    for f in new_best:
        if f not in seen_fields:
            seen_fields.append(f)

    for f in seen_fields:
        p_it = prev_best.get(f)
        n_it = new_best.get(f)
        if not p_it and not n_it:
            continue
        p_status: ItemStatus = p_it.status if p_it else "missing"
        n_status: ItemStatus = n_it.status if n_it else "missing"
        if p_status == "missing" and n_status == "missing":
            continue
        src = n_it.quote_span.source if n_it and n_it.quote_span else None
        quote = n_it.quote if n_it else None
        prev_quote = p_it.quote if p_it else None
        changed = (p_status != n_status) or (
            src is not None and src != "request" and (prev_quote or "").lower() != (quote or "").lower()
        )
        rows.append(
            ReplyDiffRow(
                field=f,
                field_label=FIELD_META[f].label,
                previous_status=p_status,
                new_status=n_status,
                source=src,
                previous_quote=prev_quote,
                quote=quote,
                changed=changed,
            )
        )
    return rows


def build_question_templates(
    questions: List[QuestionItem],
    has_replies: bool = False,
) -> Tuple[Dict[str, str], Dict[str, QuestionTemplateParts]]:
    """Build fixed, deterministic question message templates in code (never from model text)."""
    if has_replies and questions:
        n = len(questions)
        num_words = {
            1: "One",
            2: "Two",
            3: "Three",
            4: "Four",
            5: "Five",
            6: "Six",
            7: "Seven",
            8: "Eight",
            9: "Nine",
            10: "Ten",
        }
        count_txt = num_words.get(n, str(n))
        noun = "thing" if n == 1 else "things"
        lead = f"Thanks, that helps. {count_txt} more {noun}:"
        parts: Dict[str, QuestionTemplateParts] = {
            "formal_email": QuestionTemplateParts(
                intro=f"Hi,\n\n{lead}\n\n",
                outro="\n\nBest regards,",
                item_separator=". ",
                empty_text="All key project details are confirmed — no open questions!",
            ),
            "short_chat": QuestionTemplateParts(
                intro=f"{lead}\n\n",
                outro="",
                item_separator=") ",
                empty_text="All key project details are confirmed — no open questions!",
            ),
            "numbered_list": QuestionTemplateParts(
                intro=f"{lead}\n\n",
                outro="",
                item_separator=". ",
                empty_text="All key project details are confirmed — no open questions!",
            ),
        }
    else:
        parts = {
            "formal_email": QuestionTemplateParts(
                intro="Hi,\n\nThanks for sharing the project details. Before I prepare a quote and timeline, could you please confirm the points below?\n\n",
                outro="\n\nBest regards,",
                item_separator=". ",
                empty_text="All key project details are confirmed — no open questions!",
            ),
            "short_chat": QuestionTemplateParts(
                intro="Quick questions before we start:\n\n",
                outro="",
                item_separator=") ",
                empty_text="All key project details are confirmed — no open questions!",
            ),
            "numbered_list": QuestionTemplateParts(
                intro="Questions to clarify before quoting:\n\n",
                outro="",
                item_separator=". ",
                empty_text="All key project details are confirmed — no open questions!",
            ),
        }

    rendered: Dict[str, str] = {}
    for key, tpl in parts.items():
        if not questions:
            rendered[key] = tpl.empty_text
        else:
            body_lines = [f"{q.rank}{tpl.item_separator}{q.question}" for q in questions]
            rendered[key] = f"{tpl.intro}{chr(10).join(body_lines)}{tpl.outro}".strip()

    return rendered, parts
