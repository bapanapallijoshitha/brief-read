from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
from .lexicon import (
    CONFIRMED_PATTERNS,
    CONTEXT_PATTERNS,
    CORRECTION_CUES,
    FIELD_META,
    HEDGING_CUES_RE,
    NEGATION_CUES_RE,
    NON_EXCLUSION_NEG_RE,
    RED_FLAG_LEXICON,
    SPAM_LEXICON,
    TRAILING_NEGATION_RE,
    UNCERTAINTY_CUES_RE,
    VAGUE_LEXICON,
    features_share_concept,
    parse_currency_amount,
)
from .normalizer import normalize_currency_info, normalize_date_info
from .preprocessor import preprocess_text
from .schemas import (
    FieldName,
    QuoteSource,
    QuoteSpan,
    RedFlag,
    ReviewItem,
    SpamReport,
    SpamSignal,
)

# Ambiguous numeric slash dates like 03/04 or 5/6 (both parts <= 12, no 4-digit year)
_AMBIGUOUS_SLASH_DATE_RE = re.compile(
    r"(?:\b(?:deadline|by|before|on|due|live by)\s+)?(?<!\d/)\b(0?[1-9]|1[0-2])/(0?[1-9]|1[0-2])\b(?!/\d)",
    re.IGNORECASE,
)

# Approximate page/screen ranges like "5-10 pages" or "3 to 5 screens"
_RANGE_SCOPE_RE = re.compile(
    r"\b\d+\s*(?:-|–|to)\s*\d+\s+(?:pages?|screens?|views?|posts?|articles?)\b",
    re.IGNORECASE,
)

_TRAILING_REQ_SPLIT_RE = re.compile(
    r"\b(?:and|but)\s+(?:(?:we|i)\s+(?:currently\s+)?have|need|needs|want|wants|would\s+like|looking\s+for|require|requires)\b",
    re.IGNORECASE,
)

_TRAILING_HEDGE_RE = re.compile(
    r"\b(?:if\s+possible|maybe|optionally|optional|later|phase\s*2)\b",
    re.IGNORECASE,
)

_CLAUSE_SEPS = (".", "!", "?", ";", ":", "\n", ",", "\u2014", "\u2013")
_SENTENCE_SEPS = (".", "!", "?", ";", "\n")


def _find_clause_correction_cue(text: str, match_start: int) -> Optional[str]:
    """Return correction cue id if a correction cue starts the clause/sentence leading into match_start."""
    # Check immediate clause (including comma-chained correction cues like ', sorry, I mean ')
    # Stop if another substantive content word appeared after an earlier cue across a comma
    c_start = 0
    for idx in range(match_start - 1, -1, -1):
        if text[idx] in _SENTENCE_SEPS:
            c_start = idx + 1
            break
    sent_prefix = text[c_start:match_start]
    if not sent_prefix.strip():
        return None

    # Narrow window after the last comma if there's non-cue text between cue and match_start
    best_pos = -1
    best_cue: Optional[str] = None
    clause_break_chars = set(".!?;,\n\u2014\u2013-:")
    for rule in CORRECTION_CUES:
        for m in re.finditer(rule.pattern, sent_prefix, re.IGNORECASE):
            trimmed_before = sent_prefix[: m.start()].rstrip()
            if not trimmed_before or trimmed_before[-1] in clause_break_chars:
                # Ensure no comma-separated unrelated clause lies between cue end and match_start
                between = sent_prefix[m.end() :]
                # Allow chaining like ', I mean ' or short modifier words, reject if comma follows substantive clause
                if "," in between:
                    # Only allow if text after the last comma also has a correction cue or pure filler
                    after_comma = between.rsplit(",", 1)[-1]
                    has_later_cue = any(re.search(r2.pattern, after_comma, re.IGNORECASE) for r2 in CORRECTION_CUES)
                    if not has_later_cue and len(after_comma.strip()) > 0 and len(between.split(",")[0].strip()) > 12:
                        continue
                if m.start() >= best_pos:
                    best_pos = m.start()
                    best_cue = rule.cue_id
    return best_cue


def _apply_corrections_in_list(
    items: List[ReviewItem],
    cand_cues: Dict[str, Optional[str]],
) -> None:
    """Mark earlier same-field items superseded when a later item follows a clause-initial correction cue."""
    for idx, later in enumerate(items):
        if later.is_context or later.status == "missing":
            continue
        cue = cand_cues.get(later.id) or later.correction_cue
        if not cue:
            continue

        # Clear temporary candidate if we don't find a predecessor
        targets: List[ReviewItem] = []
        for prev in items[:idx]:
            if (
                prev.is_context
                or prev.status == "missing"
                or prev.superseded_by is not None
                or prev.field != later.field
            ):
                continue
            if later.field in ("features", "integrations"):
                if features_share_concept(prev.quote or "", later.quote or ""):
                    targets.append(prev)
            else:
                targets.append(prev)

        if not targets:
            later.correction_cue = None
            continue

        for earlier in targets:
            earlier.superseded_by = later.id
            earlier.correction_cue = cue
            earlier.note = "Superseded by client correction"
            earlier.display_status = "superseded"

        later.correction_cue = cue
        is_ambiguous = (
            later.reason_code in ("vague_term", "hedged", "reference_only", "missing_value")
            or (later.rule_id or "").startswith(("VAGUE_", "RULE_"))
        )
        if is_ambiguous:
            later.status = "unclear"
            later.ambiguous_correction = True
            later.needs_user_check = True
            later.note = "Client corrected an earlier statement, though wording remains ambiguous."
        else:
            later.status = "confirmed"
            later.needs_user_check = False
            later.negation_detected = False
            later.reason_code = "explicit"
            later.note = "Client corrected an earlier statement"


def _clause_bounds(text: str, start: int, end: int, seps: Tuple[str, ...] = _CLAUSE_SEPS) -> Tuple[int, int]:
    """Return (clause_start, clause_end) enclosing [start, end] bounded by punctuation."""
    c_start = 0
    for idx in range(start - 1, -1, -1):
        if text[idx] in seps:
            c_start = idx + 1
            break
    c_end = len(text)
    for idx in range(end, len(text)):
        if text[idx] in seps:
            c_end = idx
            break
    return c_start, c_end


def _find_uncertainty_cue(text: str, match_start: int, match_end: int) -> Optional[str]:
    c_start, c_end = _clause_bounds(text, match_start, match_end)
    prefix = text[max(c_start, match_start - 60) : match_start]
    m_pre = UNCERTAINTY_CUES_RE.search(prefix)
    if m_pre:
        return m_pre.group(0)
    suffix = text[match_end : min(c_end, match_end + 35)]
    if re.search(r"\b(?:is\s+)?(?:yet\s+to\s+be\s+decided|undecided|not\s+sure\s+yet)\b", suffix, re.IGNORECASE):
        return suffix.strip()
    return None


def _find_negation_cue(text: str, match_start: int, match_end: Optional[int] = None) -> Optional[str]:
    c_start, c_end = _clause_bounds(text, match_start, match_end if match_end is not None else match_start)
    window_start = max(c_start, match_start - 45)
    prefix = text[window_start:match_start]
    # Ignore quantitative upper/lower bounds like "no later than", "no more than", "not less than"
    masked_prefix = NON_EXCLUSION_NEG_RE.sub(lambda m: " " * len(m.group(0)), prefix)
    m = NEGATION_CUES_RE.search(masked_prefix)
    if m:
        return m.group(0)
    if match_end is not None:
        suffix = text[match_end : min(c_end, match_end + 35)]
        m_suf = TRAILING_NEGATION_RE.search(suffix)
        if m_suf:
            return m_suf.group(0).strip()
    return None


def _find_hedging_cue(text: str, match_start: int, match_end: int) -> Optional[str]:
    c_start, c_end = _clause_bounds(text, match_start, match_end)
    prefix = text[max(c_start, match_start - 45) : match_start]
    # Mask idioms like "no later than" so 'later' inside a quantitative deadline bound does not hedge it
    masked_prefix = NON_EXCLUSION_NEG_RE.sub(lambda m: " " * len(m.group(0)), prefix)
    m_pre = HEDGING_CUES_RE.search(masked_prefix)
    if m_pre:
        return m_pre.group(0)
    suffix = text[match_end : min(c_end, match_end + 35)]
    m_suf = _TRAILING_HEDGE_RE.search(suffix)
    return m_suf.group(0) if m_suf else None


def _expand_negated_quote(text: str, match_start: int, match_end: int) -> Tuple[int, int]:
    """Include an adjacent negation cue in the quote so the user sees full context."""
    c_start, _ = _clause_bounds(text, match_start, match_end)
    window_start = max(c_start, match_start - 45)
    prefix = text[window_start:match_start]
    m = NEGATION_CUES_RE.search(prefix)
    if m:
        return window_start + m.start(), match_end
    return match_start, match_end


def _inside_any_span(start: int, end: int, spans: List[Tuple[int, int]]) -> bool:
    return any(s <= start and end <= e for s, e in spans)


def _assign_deliverable_groups(items: List[ReviewItem], text: str) -> None:
    """When multiple deliverables exist, associate nearby scope/budget/deadline items with their deliverable."""
    deliverables = [
        (it.quote_span.start, it.quote_span.end, it.deliverable_group)
        for it in items
        if it.field == "project_type" and it.deliverable_group and it.quote_span
    ]
    distinct_tags = {tag for _, _, tag in deliverables}
    if len(distinct_tags) < 2:
        return

    deliverables.sort(key=lambda d: d[0])
    target_fields = {"pages_or_scope", "budget", "deadline", "features", "platform_or_stack"}

    for it in items:
        if it.is_context or it.deliverable_group or it.field not in target_fields or not it.quote_span:
            continue
        pos = it.quote_span.start
        s_start, s_end = _clause_bounds(text, pos, it.quote_span.end, seps=_SENTENCE_SEPS)

        # Find nearest deliverable preceding or sharing the immediate clause without crossing a later deliverable
        preceding = [d for d in deliverables if s_start <= d[0] <= pos]
        if preceding:
            it.deliverable_group = preceding[-1][2]
            continue

        # Fallback: single deliverable in the same sentence
        in_sentence = [d for d in deliverables if s_start <= d[0] and d[1] <= s_end]
        unique_sentence_tags = list({d[2] for d in in_sentence})
        if len(unique_sentence_tags) == 1:
            it.deliverable_group = unique_sentence_tags[0]


def _run_rule_engine_on_source_with_cues(
    text: str, source: QuoteSource, id_prefix: str
) -> Tuple[List[ReviewItem], List[RedFlag], Dict[str, Optional[str]]]:
    """Run deterministic extraction and return (items, red_flags, candidate_correction_cues)."""
    if not text:
        return [], [], {}

    prep = preprocess_text(text)
    scan_text = prep.masked_text

    items: List[ReviewItem] = []
    red_flags: List[RedFlag] = []
    cand_cues: Dict[str, Optional[str]] = {}
    seen_spans: set[Tuple[FieldName, int, int]] = set()
    context_spans: List[Tuple[int, int]] = []
    counter = 0

    # 0. Context extraction ("I run a bakery", "we have 3 branches", "for local pet walkers") — never requirements
    for rule in CONTEXT_PATTERNS:
        for match in re.finditer(rule.pattern, scan_text, re.IGNORECASE):
            start, end = match.span(1) if match.lastindex else match.span()
            raw_ctx = scan_text[start:end]
            split_m = _TRAILING_REQ_SPLIT_RE.search(raw_ctx)
            if split_m:
                end = start + split_m.start()
            quote = text[start:end].strip(" ,;:-")
            if not quote:
                continue
            start = text.find(quote, start, end + 1)
            if start == -1:
                continue
            end = start + len(quote)
            if any(not (end <= s or e <= start) for s, e in context_spans):
                continue
            context_spans.append((start, end))
            counter += 1
            meta = FIELD_META["about_client"]
            sp_name, turn_idx, is_q = prep.speaker_for_span(start, end)
            items.append(
                ReviewItem(
                    id=f"{id_prefix}-ctx-{counter}",
                    category="context",
                    field="about_client",
                    field_label=meta.label,
                    status="confirmed",
                    summary=f"{meta.label}: background",
                    quote=quote,
                    quote_span=QuoteSpan(start=start, end=end, source=source, text=quote),
                    detected_by="rules",
                    note="Background context about the client — not counted as a project requirement.",
                    rule_id=rule.rule_id,
                    reason_code="context_only",
                    confidence="medium",
                    is_context=True,
                    speaker=sp_name,
                    turn_index=turn_idx,
                    is_quoted=is_q,
                )
            )

    # 0a. Ambiguous numeric slash dates (e.g. 03/04) -> mark unclear, do not guess DD/MM vs MM/DD
    for match in _AMBIGUOUS_SLASH_DATE_RE.finditer(scan_text):
        start, end = match.span()
        if _inside_any_span(start, end, context_spans):
            continue
        seen_spans.add(("deadline", start, end))
        counter += 1
        quote = text[start:end]
        sp_name, turn_idx, is_q = prep.speaker_for_span(start, end)
        items.append(
            ReviewItem(
                id=f"{id_prefix}-ambd-{counter}",
                category="date",
                field="deadline",
                field_label=FIELD_META["deadline"].label,
                status="unclear",
                summary=f"{FIELD_META['deadline'].label}: ambiguous date",
                quote=quote,
                quote_span=QuoteSpan(start=start, end=end, source=source, text=quote),
                detected_by="rules",
                note="Numeric date (DD/MM vs MM/DD) is ambiguous without month name or year — verify exact date.",
                needs_user_check=True,
                rule_id="RULE_AMBIGUOUS_DATE",
                reason_code="vague_term",
                cue_word=quote,
                confidence="check",
                normalized_unit="unresolved_date",
                normalized_display="date not resolved",
                speaker=sp_name,
                turn_index=turn_idx,
                is_quoted=is_q,
            )
        )

    # 0b. Approximate deliverable ranges (e.g. 5-10 pages) -> mark unclear
    for match in _RANGE_SCOPE_RE.finditer(scan_text):
        start, end = match.span()
        if _inside_any_span(start, end, context_spans):
            continue
        seen_spans.add(("pages_or_scope", start, end))
        counter += 1
        quote = text[start:end]
        sp_name, turn_idx, is_q = prep.speaker_for_span(start, end)
        items.append(
            ReviewItem(
                id=f"{id_prefix}-rng-{counter}",
                category="deliverable",
                field="pages_or_scope",
                field_label=FIELD_META["pages_or_scope"].label,
                status="unclear",
                summary=f"{FIELD_META['pages_or_scope'].label}: approximate range",
                quote=quote,
                quote_span=QuoteSpan(start=start, end=end, source=source, text=quote),
                detected_by="rules",
                note="Range given instead of exact count — confirm exact deliverables before quoting.",
                needs_user_check=True,
                rule_id="RULE_SCOPE_RANGE",
                reason_code="vague_term",
                cue_word=quote,
                confidence="check",
                speaker=sp_name,
                turn_index=turn_idx,
                is_quoted=is_q,
            )
        )

    # 1. Confirmed pattern table (with clause-scoped negation & hedging checks across EVERY field)
    for rule in CONFIRMED_PATTERNS:
        for match in re.finditer(rule.pattern, scan_text, re.IGNORECASE):
            start, end = match.span()
            if rule.rule_id == "DATE_DURATION":
                m_to = re.search(
                    r"\bfrom\s+\d+(?:[-\s]+(?:business\s+)?(?:days?|weeks?|months?))?\s+to\s+(\d+[-\s]+(?:business\s+)?(?:days?|weeks?|months?))\b",
                    scan_text[start:end],
                    re.IGNORECASE,
                )
                if m_to:
                    start = start + m_to.start(1)
            elif rule.rule_id == "BUDGET_CURRENCY":
                pre_from = scan_text[max(0, start - 10) : start]
                if re.search(r"\bfrom\s+$", pre_from, re.IGNORECASE):
                    m_bud_to = re.search(r"\s+\bto\b\s+(.+)$", scan_text[start:end], re.IGNORECASE)
                    if m_bud_to:
                        start = start + m_bud_to.start(1)
            if _inside_any_span(start, end, context_spans) and rule.field in (
                "project_type",
                "features",
                "pages_or_scope",
                "platform_or_stack",
                "target_audience",
            ):
                continue

            uncertain_cue = _find_uncertainty_cue(scan_text, start, end)
            neg_cue = None if uncertain_cue else _find_negation_cue(scan_text, start, end)
            hedge_cue = uncertain_cue or (None if neg_cue else _find_hedging_cue(scan_text, start, end))
            if neg_cue:
                start, end = _expand_negated_quote(scan_text, start, end)

            key = (rule.field, start, end)
            if key in seen_spans:
                continue
            if any(
                f == rule.field and not (end <= s or e <= start)
                for (f, s, e) in seen_spans
            ):
                continue

            # Do not misclassify conversational scheduling ("speaking next week", "call you Monday") as a delivery deadline
            if rule.rule_id == "DATE_STANDALONE" and re.search(r"\bnext\s+week\b", scan_text[start:end], re.IGNORECASE):
                c_s, _ = _clause_bounds(scan_text, start, end)
                if re.search(
                    r"\b(?:speak(?:ing)?|talk(?:ing)?|chat(?:ting)?|call(?:ing)?|meet(?:ing)?|touch\s+base|catch\s+up|follow\s+up|check\s+in)\b",
                    scan_text[max(c_s, start - 28) : start],
                    re.IGNORECASE,
                ):
                    continue
            # Do not misclassify client-provided logo/assets as "logo design" project type
            if rule.rule_id == "PT_LOGO_DESIGN" and "logo" in scan_text[start:end].lower() and "design" not in scan_text[start:end].lower():
                c_s, c_e = _clause_bounds(scan_text, start, end)
                if re.search(r"\b(?:provide|provides|provided|supply|send|share|have|our|own|existing|client[- ]provided)\b", scan_text[c_s:end], re.IGNORECASE):
                    continue
            # Suppress PT_UI_DESIGN when client says they already supply/have their own wireframes/Figma reference
            if rule.rule_id == "PT_UI_DESIGN" and any(
                it.rule_id == "STYLE_CONCRETE"
                and it.quote_span is not None
                and not (end <= it.quote_span.start or it.quote_span.end <= start)
                for it in items
            ):
                continue
            # Do not emit a duplicate feature item (e.g. 'blog') inside a named page deliverable ('Blog page')
            if rule.rule_id == "FEAT_BLOG" and any(
                it.field == "pages_or_scope"
                and it.rule_id in ("SCOPE_NAMED_PAGES", "SCOPE_NAMED_PAGE_SINGLE")
                and it.quote_span is not None
                and it.quote_span.start <= start
                and end <= it.quote_span.end
                for it in items
            ):
                continue
            # Do not emit duplicate feature 'e-commerce' when already extracted as PT_ECOMMERCE project_type
            if rule.rule_id == "FEAT_ECOMMERCE" and any(
                it.field == "project_type"
                and it.rule_id == "PT_ECOMMERCE"
                and it.quote_span is not None
                and it.quote_span.start <= start
                and end <= it.quote_span.end
                for it in items
            ):
                continue

            seen_spans.add(key)
            # Suppress redundant subjective style words ('modern', 'clean') in the same sentence as a concrete style reference
            if rule.field == "visual_style":
                s_start, s_end = _clause_bounds(scan_text, start, end, seps=_SENTENCE_SEPS)
                has_concrete_style = any(
                    it.field == "visual_style"
                    and it.status == "confirmed"
                    and it.quote_span
                    and s_start <= it.quote_span.start
                    and it.quote_span.end <= s_end
                    for it in items
                )
                if has_concrete_style:
                    continue
            # Suppress vague reference site if covered by STYLE_CONCRETE
            if rule.rule_id == "VAGUE_REFERENCE_SITE":
                if any(
                    it.rule_id == "STYLE_CONCRETE"
                    and it.quote_span
                    and not (end <= it.quote_span.start or it.quote_span.end <= start)
                    for it in items
                ):
                    continue
            counter += 1
            quote = text[start:end]
            meta = FIELD_META[rule.field]
            norm_val: Optional[float] = None
            norm_unit: Optional[str] = None
            norm_disp: Optional[str] = None
            if rule.field == "budget":
                norm_val, norm_unit, norm_disp = normalize_currency_info(quote)
                if norm_val is None:
                    norm_val = parse_currency_amount(quote)
            elif rule.field == "deadline":
                norm_val, norm_unit, norm_disp = normalize_date_info(quote)
            sp_name, turn_idx, is_q = prep.speaker_for_span(start, end)
            item_id = f"{id_prefix}-r-{counter}"
            cand_cues[item_id] = _find_clause_correction_cue(scan_text, start)

            if neg_cue:
                items.append(
                    ReviewItem(
                        id=item_id,
                        category=rule.category,
                        field=rule.field,
                        field_label=meta.label,
                        status="unclear",
                        summary=f"{meta.label}: excluded",
                        quote=quote,
                        quote_span=QuoteSpan(
                            start=start, end=end, source=source, text=quote
                        ),
                        detected_by="rules",
                        note="Negation cue detected in clause — verify whether excluded or out of scope (never auto-confirmed).",
                        negation_detected=True,
                        needs_user_check=True,
                        rule_id=rule.rule_id,
                        reason_code="negated",
                        cue_word=neg_cue,
                        confidence="check",
                        deliverable_group=rule.deliverable_tag,
                        normalized_value=norm_val,
                        normalized_unit=norm_unit,
                        normalized_display=norm_disp,
                        speaker=sp_name,
                        turn_index=turn_idx,
                        is_quoted=is_q,
                    )
                )
            elif hedge_cue:
                items.append(
                    ReviewItem(
                        id=item_id,
                        category=rule.category,
                        field=rule.field,
                        field_label=meta.label,
                        status="unclear",
                        summary=f"{meta.label}: hedged",
                        quote=quote,
                        quote_span=QuoteSpan(
                            start=start, end=end, source=source, text=quote
                        ),
                        detected_by="rules",
                        note=f"Hedging cue ('{hedge_cue}') detected — confirm whether required in v1.",
                        needs_user_check=True,
                        rule_id=rule.rule_id,
                        reason_code="hedged",
                        cue_word=hedge_cue,
                        confidence="check",
                        deliverable_group=rule.deliverable_tag,
                        normalized_value=norm_val,
                        normalized_unit=norm_unit,
                        normalized_display=norm_disp,
                        speaker=sp_name,
                        turn_index=turn_idx,
                        is_quoted=is_q,
                    )
                )
            else:
                items.append(
                    ReviewItem(
                        id=item_id,
                        category=rule.category,
                        field=rule.field,
                        field_label=meta.label,
                        status="confirmed",
                        summary=f"{meta.label}: confirmed",
                        quote=quote,
                        quote_span=QuoteSpan(
                            start=start, end=end, source=source, text=quote
                        ),
                        detected_by="rules",
                        rule_id=rule.rule_id,
                        reason_code="explicit",
                        cue_word=None,
                        confidence="medium",
                        deliverable_group=rule.deliverable_tag,
                        normalized_value=norm_val,
                        normalized_unit=norm_unit,
                        normalized_display=norm_disp,
                        speaker=sp_name,
                        turn_index=turn_idx,
                        is_quoted=is_q,
                    )
                )

    # 2. Vague-term lexicon matching
    for rule in VAGUE_LEXICON:
        for match in re.finditer(rule.pattern, scan_text, re.IGNORECASE):
            start, end = match.span(1) if match.lastindex else match.span()
            if _inside_any_span(start, end, context_spans):
                continue
            key = (rule.field, start, end)
            if key in seen_spans:
                continue
            if any(
                f == rule.field and not (end <= s or e <= start)
                for (f, s, e) in seen_spans
            ):
                continue
            seen_spans.add(key)
            # Suppress redundant subjective style words ('modern', 'clean') in the same sentence as a concrete style reference
            if rule.field == "visual_style":
                s_start, s_end = _clause_bounds(scan_text, start, end, seps=_SENTENCE_SEPS)
                has_concrete_style = any(
                    it.field == "visual_style"
                    and it.status == "confirmed"
                    and it.quote_span
                    and s_start <= it.quote_span.start
                    and it.quote_span.end <= s_end
                    for it in items
                )
                if has_concrete_style:
                    continue
            # Suppress vague reference site if covered by STYLE_CONCRETE
            if rule.rule_id == "VAGUE_REFERENCE_SITE":
                if any(
                    it.rule_id == "STYLE_CONCRETE"
                    and it.quote_span
                    and not (end <= it.quote_span.start or it.quote_span.end <= start)
                    for it in items
                ):
                    continue
            counter += 1
            quote = text[start:end]
            meta = FIELD_META[rule.field]
            uncertain_cue = _find_uncertainty_cue(scan_text, start, end)
            neg_cue = None if uncertain_cue else _find_negation_cue(scan_text, start, end)
            hedge_cue = uncertain_cue or (None if neg_cue else _find_hedging_cue(scan_text, start, end))
            negated = bool(neg_cue)
            sp_name, turn_idx, is_q = prep.speaker_for_span(start, end)
            v_id = f"{id_prefix}-v-{counter}"
            cand_cues[v_id] = _find_clause_correction_cue(scan_text, start)

            items.append(
                ReviewItem(
                    id=v_id,
                    category=rule.category,
                    field=rule.field,
                    field_label=meta.label,
                    status="unclear",
                    summary=(
                        "Performance requirement: needs metrics"
                        if rule.rule_id == "VAGUE_PERFORMANCE"
                        else f"{meta.label}: vague"
                    ),
                    quote=quote,
                    quote_span=QuoteSpan(
                        start=start, end=end, source=source, text=quote
                    ),
                    detected_by="rules",
                    note=rule.note,
                    negation_detected=negated,
                    needs_user_check=negated or bool(uncertain_cue or hedge_cue),
                    rule_id=rule.rule_id,
                    reason_code="negated" if negated else ("hedged" if (uncertain_cue or hedge_cue) else rule.reason_code),
                    cue_word=neg_cue or hedge_cue or quote,
                    confidence="check" if negated else "medium",
                    normalized_unit="unresolved_date" if rule.field == "deadline" else None,
                    normalized_display="date not resolved" if rule.field == "deadline" else None,
                    speaker=sp_name,
                    turn_index=turn_idx,
                    is_quoted=is_q,
                )
            )

    # Group per-deliverable details when multiple project deliverables exist
    _assign_deliverable_groups(items, scan_text)

    # Sort items by appearance order before resolving same-message corrections
    items.sort(key=lambda it: it.quote_span.start if it.quote_span else 0)

    # 3. Red-flag phrase detection
    seen_flags: set[Tuple[int, int]] = set()
    for rule in RED_FLAG_LEXICON:
        for match in re.finditer(rule.pattern, scan_text, re.IGNORECASE):
            start, end = match.span()
            if any(not (end <= s or e <= start) for (s, e) in seen_flags):
                continue
            seen_flags.add((start, end))
            quote = text[start:end]
            red_flags.append(
                RedFlag(
                    phrase=quote,
                    quote_span=QuoteSpan(
                        start=start, end=end, source=source, text=quote
                    ),
                    reason=rule.reason,
                    severity=rule.severity,  # type: ignore[arg-type]
                    field=rule.field,
                    rule_id=rule.rule_id,
                )
            )

    return items, red_flags, cand_cues


def run_rule_engine_on_source(
    text: str, source: QuoteSource, id_prefix: str
) -> Tuple[List[ReviewItem], List[RedFlag]]:
    """Run deterministic pattern & lexicon extraction against one text source."""
    items, red_flags, cand_cues = _run_rule_engine_on_source_with_cues(text, source, id_prefix)
    _apply_corrections_in_list(items, cand_cues)
    return items, red_flags


_MSG_SOURCE_RANK = {"request": 0, "reply": 1, "reply_1": 1, "reply_2": 2, "reply_3": 3}


def _norm_compare(s: str) -> str:
    return re.sub(r"[\s\-_]+", " ", (s or "").lower()).strip()


def _apply_reply_resolution(
    all_items: List[ReviewItem],
    all_cues: Dict[str, Optional[str]],
) -> List[ReviewItem]:
    """
    Across sequential messages (request -> reply_1 -> reply_2 -> reply_3):
    1. Drop duplicate vague terms in replies when already present or resolved by reply.
    2. Newer confirmed reply values supersede earlier confirmed same-field items (Changed in reply: A -> B).
    3. Newer confirmed reply values resolve earlier unclear items for the same field (resolved_by_reply=True).
    """
    drop_ids: set[str] = set()

    for idx, later in enumerate(all_items):
        if later.is_context or later.status == "missing" or not later.quote_span:
            continue
        m_later = _MSG_SOURCE_RANK.get(later.quote_span.source, 0)
        if m_later == 0:
            continue

        # 1. Prevent duplicate vague term from reply if same field/term already in earlier message or resolved in same reply
        if later.status == "unclear" and not later.negation_detected:
            later_q = _norm_compare(later.quote or "")
            already_present = any(
                not prev.is_context
                and prev.status == "unclear"
                and prev.quote_span is not None
                and _MSG_SOURCE_RANK.get(prev.quote_span.source, 0) < m_later
                and prev.field == later.field
                and _norm_compare(prev.quote or "") == later_q
                for prev in all_items[:idx]
            )
            resolved_same_reply = any(
                not sib.is_context
                and sib.status == "confirmed"
                and sib.quote_span is not None
                and sib.quote_span.source == later.quote_span.source
                and sib.field == later.field
                for sib in all_items
            )
            if already_present or resolved_same_reply:
                drop_ids.add(later.id)
                continue

        # 2. Concrete confirmed reply values resolve earlier unclear items and supersede earlier confirmed values
        if later.status == "confirmed" and not later.negation_detected:
            cue = all_cues.get(later.id)
            for prev in all_items[:idx]:
                if prev.id in drop_ids or prev.is_context or prev.status == "missing" or not prev.quote_span:
                    continue
                if _MSG_SOURCE_RANK.get(prev.quote_span.source, 0) >= m_later:
                    continue
                if prev.field != later.field or prev.superseded_by is not None or prev.resolved_by_reply:
                    continue
                if later.field in ("features", "integrations"):
                    if not features_share_concept(prev.quote or "", later.quote or ""):
                        continue

                if prev.status == "unclear":
                    prev.resolved_by_reply = True
                    prev.resolved_by_item_id = later.id
                    prev.display_status = "resolved_by_reply"
                    prev.needs_user_check = False
                    prev.note = f'Resolved by reply ("{later.quote}")'
                    later.previous_status = "unclear"
                    later.previous_quote = prev.quote
                    if not later.change_type:
                        later.change_type = "resolved"
                elif prev.status == "confirmed":
                    # Only supersede if different value (or explicit correction cue)
                    if _norm_compare(prev.quote or "") != _norm_compare(later.quote or "") or cue:
                        prev.superseded_by = later.id
                        prev.display_status = "superseded"
                        if cue:
                            prev.correction_cue = cue
                            later.correction_cue = cue
                        prev.note = f"Changed in reply: {prev.quote} -> {later.quote}"
                        later.change_type = "updated"
                        later.previous_status = "confirmed"
                        later.previous_quote = prev.quote
                        later.note = f"Changed in reply: {prev.quote} -> {later.quote}"

    return [it for it in all_items if it.id not in drop_ids]


def run_rule_engine(
    request_text: str,
    reply_text: Optional[str] = None,
    named_replies: Optional[List[Tuple[QuoteSource, str]]] = None,
) -> Tuple[List[ReviewItem], List[RedFlag]]:
    """Run deterministic rule engine across request and optional client replies."""
    req_items, all_flags, all_cues = _run_rule_engine_on_source_with_cues(
        request_text, "request", "req"
    )
    _apply_corrections_in_list(req_items, all_cues)
    all_items: List[ReviewItem] = list(req_items)

    if named_replies:
        for idx, (src, r_txt) in enumerate(named_replies, start=1):
            if r_txt:
                r_items, r_flags, r_cues = _run_rule_engine_on_source_with_cues(
                    r_txt, src, f"rep{idx}"
                )
                _apply_corrections_in_list(r_items, r_cues)
                all_items.extend(r_items)
                all_flags.extend(r_flags)
                all_cues.update(r_cues)
    elif reply_text:
        rep_items, rep_flags, rep_cues = _run_rule_engine_on_source_with_cues(
            reply_text, "reply", "rep"
        )
        _apply_corrections_in_list(rep_items, rep_cues)
        all_items.extend(rep_items)
        all_flags.extend(rep_flags)
        all_cues.update(rep_cues)

    if named_replies or reply_text:
        all_items = _apply_reply_resolution(all_items, all_cues)

    return all_items, all_flags


_GIBBERISH_TOKEN_RE = re.compile(r"\b[bcdfghjklmnpqrstvwxz]{9,}\b|([a-zA-Z0-9])\1{8,}", re.IGNORECASE)
_URL_ONLY_RE = re.compile(r"https?://\S+", re.IGNORECASE)


def detect_spam_signals(
    request_text: str,
    reply_text: Optional[str] = None,
    named_replies: Optional[List[Tuple[QuoteSource, str]]] = None,
) -> SpamReport:
    """Detect deterministic scam, phishing, bulk SEO spam, and gibberish indicators per message."""
    sources: List[Tuple[QuoteSource, str]] = [("request", request_text)]
    if named_replies:
        sources.extend((src, txt) for src, txt in named_replies if txt)
    elif reply_text:
        sources.append(("reply", reply_text))

    signals: List[SpamSignal] = []
    seen_spans: set[Tuple[str, int, int]] = set()

    for src, txt in sources:
        if not txt:
            continue
        for rule in SPAM_LEXICON:
            for match in re.finditer(rule.pattern, txt, re.IGNORECASE):
                start, end = match.span()
                if any(s == src and not (end <= st or en <= start) for (s, st, en) in seen_spans):
                    continue
                seen_spans.add((src, start, end))
                quote = txt[start:end]
                signals.append(
                    SpamSignal(
                        rule_id=rule.rule_id,
                        category=rule.category,  # type: ignore[arg-type]
                        quote=quote,
                        quote_span=QuoteSpan(start=start, end=end, source=src, text=quote),
                        reason=rule.reason,
                        severity=rule.severity,  # type: ignore[arg-type]
                    )
                )

        for match in _GIBBERISH_TOKEN_RE.finditer(txt):
            start, end = match.span()
            if any(s == src and not (end <= st or en <= start) for (s, st, en) in seen_spans):
                continue
            seen_spans.add((src, start, end))
            quote = txt[start:end]
            signals.append(
                SpamSignal(
                    rule_id="SPAM_GIBBERISH",
                    category="gibberish",
                    quote=quote,
                    quote_span=QuoteSpan(start=start, end=end, source=src, text=quote),
                    reason="Repeated characters or unintelligible text with no clear project intent.",
                    severity="warning",
                )
            )

        urls = list(_URL_ONLY_RE.finditer(txt))
        if urls:
            stripped_words = re.findall(r"[A-Za-z]{3,}", _URL_ONLY_RE.sub(" ", txt))
            if len(stripped_words) <= 2:
                first_url = urls[0]
                start, end = first_url.span()
                if not any(s == src and not (end <= st or en <= start) for (s, st, en) in seen_spans):
                    seen_spans.add((src, start, end))
                    quote = txt[start:end]
                    signals.append(
                        SpamSignal(
                            rule_id="SPAM_LINK_DUMP",
                            category="phishing_link",
                            quote=quote,
                            quote_span=QuoteSpan(start=start, end=end, source=src, text=quote),
                            reason="Link-only message without real project details — treat suspicious links cautiously.",
                            severity="warning",
                        )
                    )

    score = min(100, sum(50 if s.severity == "serious" else 25 for s in signals))
    if score >= 50:
        risk_level = "high"
        is_spam = True
        summary = f"High spam/scam risk ({len(signals)} indicator{'s' if len(signals) != 1 else ''} flagged) — verify sender before replying."
    elif score > 0:
        risk_level = "low"
        is_spam = False
        summary = f"Caution: {len(signals)} suspicious phrase{'s' if len(signals) != 1 else ''} detected — verify legitimacy."
    else:
        risk_level = "none"
        is_spam = False
        summary = "No spam or scam indicators detected."

    return SpamReport(
        is_spam_likely=is_spam,
        risk_level=risk_level,  # type: ignore[arg-type]
        score=score,
        signals=signals,
        summary=summary,
    )
