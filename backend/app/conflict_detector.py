from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
from .lexicon import FIELD_META, NUMBER_WORDS, features_share_concept, parse_currency_amount
from .schemas import ConflictItem, FieldName, ReviewItem

_PAGE_COUNT_RE = re.compile(
    rf"\b(\d+|{'|'.join(NUMBER_WORDS.keys())})[- ]+(pages?|screens?|views?)\b",
    re.IGNORECASE,
)
_MONEY_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kK])?")
_DURATION_DAYS_RE = re.compile(r"\b(\d+)[-\s]+(?:business\s+)?(days?|weeks?|months?)\b", re.IGNORECASE)
_PAGE_NAME_TOKENS_RE = re.compile(
    r"\b(home|landing|about|services?|pricing|contact|faq|blog|portfolio|checkout|cart|team|testimonials)\b",
    re.IGNORECASE,
)

# Mutually competing platforms / builders (same-category alternatives)
_PLATFORM_GROUPS: List[Tuple[str, set[str]]] = [
    ("CMS / site builder", {"wordpress", "webflow", "shopify", "wix", "squarespace", "woocommerce"}),
    ("Frontend framework", {"react", "vue", "svelte", "next.js", "nextjs"}),
    ("Mobile framework", {"flutter", "react native"}),
    ("Backend framework", {"fastapi", "django", "node.js", "nodejs"}),
]

_CONCRETE_DATE_RE = re.compile(
    r"\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\s+\d{1,2}(?:st|nd|rd|th)?"
    r"|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}"
    r"|tomorrow|next\s+(?:week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|(?:the\s+)?end\s+of\s+(?:the\s+)?(?:week|month|q[1-4]))\b",
    re.IGNORECASE,
)


def _extract_page_count(text: str) -> Optional[Tuple[int, str]]:
    m = _PAGE_COUNT_RE.search(text)
    if not m:
        return None
    raw_num = m.group(1).lower()
    unit = m.group(2).lower().rstrip("s")
    val = int(raw_num) if raw_num.isdigit() else NUMBER_WORDS.get(raw_num)
    if val is None:
        return None
    return val, unit


def _extract_named_pages_count(text: str) -> Optional[int]:
    if _PAGE_COUNT_RE.search(text):
        return None
    names = {m.group(1).lower() for m in _PAGE_NAME_TOKENS_RE.finditer(text)}
    return len(names) if len(names) >= 2 else None


def _extract_money_value(text: str) -> Optional[float]:
    return parse_currency_amount(text)


def _different_deliverables(it_a: ReviewItem, it_b: ReviewItem) -> bool:
    return bool(
        it_a.deliverable_group
        and it_b.deliverable_group
        and it_a.deliverable_group != it_b.deliverable_group
    )


def _normalize_deadline_token(text: str) -> Optional[str]:
    low = text.lower().strip()
    if any(k in low for k in ("asap", "quickly", "soon", "urgent", "fast", "rush", "right away", "immediately")):
        return None  # vague urgency is not compared against a clarified date
    if any(k in low for k in ("no rush", "whenever", "no hurry")):
        return "relaxed"
    dur_matches = list(_DURATION_DAYS_RE.finditer(low))
    if dur_matches:
        # When phrase has 'from X to Y', use the updated target duration (last match)
        m_dur = dur_matches[-1] if re.search(r"\bfrom\b.*\bto\b", low) else dur_matches[0]
        n = int(m_dur.group(1))
        unit = m_dur.group(2).lower()
        days = n * (30 if "month" in unit else 7 if "week" in unit else 1)
        return f"days:{days}"
    m_date = _CONCRETE_DATE_RE.search(low)
    if m_date:
        tok = re.sub(r"\s+", " ", m_date.group(0).lower()).strip()
        tok = re.sub(r"^the\s+", "", tok)
        return f"date:{tok}"
    return None


def _extract_urgency_bucket(text: str) -> Optional[str]:
    low = text.lower()
    if any(k in low for k in ("asap", "urgent", "immediately", "right away", "tomorrow", "quickly", "rush")):
        return "urgent"
    if any(k in low for k in ("no rush", "whenever", "next quarter", "next year", "no hurry")):
        return "relaxed"
    return None


def _extract_content_actor(text: str) -> Optional[str]:
    low = text.lower()
    if re.search(
        r"\b(?:(?:we|i|(?:the\s+)?client)(?:'ll|\s+will)?\s+(?:send|provide|provides|supply|supplies|share|give)|client[- ]provided|provided\s+by\s+(?:me|us|our\s+team|the\s+client))\b",
        low,
    ):
        return "client"
    if re.search(r"\b(?:you|builder|freelancer|agency)\s+(?:write|handle|create|provide|source)\b|\bneed you to write\b", low):
        return "builder"
    return None


def _canonical_platform(quote: str) -> str:
    low = quote.lower().strip()
    if low == "nextjs":
        return "next.js"
    if low == "nodejs":
        return "node.js"
    return low


def detect_conflicts(
    items: List[ReviewItem],
    request_text: Optional[str] = None,
    reply_text: Optional[str] = None,
) -> List[ConflictItem]:
    """Detect possible conflicting statements across confirmed/unclear items."""
    conflicts: List[ConflictItem] = []
    by_field: Dict[FieldName, List[ReviewItem]] = {}
    for it in items:
        if (
            it.status != "missing"
            and not it.is_context
            and it.superseded_by is None
            and not it.resolved_by_reply
            and it.quote
            and it.quote_span
        ):
            by_field.setdefault(it.field, []).append(it)

    counter = 0
    seen_conflict_keys: set[Tuple[FieldName, frozenset[str]]] = set()

    def _add_conflict(
        field: FieldName,
        summary: str,
        it_a: ReviewItem,
        it_b: ReviewItem,
        severity: str = "high",
    ) -> None:
        nonlocal counter
        qa = (it_a.quote or "").strip()
        qb = (it_b.quote or "").strip()
        dedup_key = (field, frozenset({qa.lower(), qb.lower()}))
        if dedup_key in seen_conflict_keys:
            return
        seen_conflict_keys.add(dedup_key)
        counter += 1
        final_summary = summary
        final_severity = severity
        same_speaker = (
            it_a.speaker
            and it_b.speaker
            and it_a.speaker.strip().lower() == it_b.speaker.strip().lower()
        )
        t_a = it_a.turn_index if it_a.turn_index is not None else (0 if it_a.is_quoted else 1)
        t_b = it_b.turn_index if it_b.turn_index is not None else (0 if it_b.is_quoted else 1)
        if same_speaker and t_a != t_b:
            newer = it_b if t_b > t_a else it_a
            older = it_a if t_b > t_a else it_b
            final_summary = f"{summary} Later message from {newer.speaker} (\"{newer.quote}\") is newer than \"{older.quote}\"."
            final_severity = "medium"
        conflicts.append(
            ConflictItem(
                id=f"conflict-{counter}",
                field=field,
                field_label=FIELD_META[field].label,
                summary=f"Possible conflict: {final_summary}",
                quote_a=qa,
                span_a=it_a.quote_span,  # type: ignore[arg-type]
                quote_b=qb,
                span_b=it_b.quote_span,  # type: ignore[arg-type]
                severity=final_severity,  # type: ignore[arg-type]
            )
        )

    # 1. Page / screen count conflicts & page count vs named page list mismatch
    scope_items = by_field.get("pages_or_scope", [])
    parsed_counts: List[Tuple[ReviewItem, int, str]] = []
    named_lists: List[Tuple[ReviewItem, int]] = []
    for it in scope_items:
        if it.negation_detected:
            continue
        parsed = _extract_page_count(it.quote or "")
        if parsed:
            parsed_counts.append((it, parsed[0], parsed[1]))
        else:
            named_cnt = _extract_named_pages_count(it.quote or "")
            if named_cnt is not None:
                named_lists.append((it, named_cnt))

    for i in range(len(parsed_counts)):
        for j in range(i + 1, len(parsed_counts)):
            it_a, cnt_a, unit_a = parsed_counts[i]
            it_b, cnt_b, unit_b = parsed_counts[j]
            if _different_deliverables(it_a, it_b):
                continue
            if unit_a == unit_b and cnt_a != cnt_b:
                _add_conflict(
                    "pages_or_scope",
                    f"conflicting {unit_a} counts — \"{it_a.quote}\" ({cnt_a}) vs \"{it_b.quote}\" ({cnt_b}).",
                    it_a,
                    it_b,
                )

    for it_cnt, cnt, unit in parsed_counts:
        if unit != "page":
            continue
        for it_list, list_cnt in named_lists:
            if cnt != list_cnt:
                _add_conflict(
                    "pages_or_scope",
                    f"page count \"{it_cnt.quote}\" ({cnt}) does not match the {list_cnt} named pages (\"{it_list.quote}\").",
                    it_cnt,
                    it_list,
                    severity="medium",
                )

    # 2. Deadline vs deadline conflicts (distinct dates/timeframes or urgent vs relaxed)
    date_items = by_field.get("deadline", [])
    for i in range(len(date_items)):
        for j in range(i + 1, len(date_items)):
            it_a, it_b = date_items[i], date_items[j]
            if it_a.quote_span and it_b.quote_span and it_a.quote_span.source == it_b.quote_span.source:
                if not (it_a.quote_span.end <= it_b.quote_span.start or it_b.quote_span.end <= it_a.quote_span.start):
                    continue
            if _different_deliverables(it_a, it_b):
                continue
            tok_a = _normalize_deadline_token(it_a.quote or "")
            tok_b = _normalize_deadline_token(it_b.quote or "")
            urg_a = _extract_urgency_bucket(it_a.quote or "")
            urg_b = _extract_urgency_bucket(it_b.quote or "")

            if (urg_a == "urgent" and urg_b == "relaxed") or (urg_a == "relaxed" and urg_b == "urgent"):
                _add_conflict(
                    "deadline",
                    f"conflicting timeline urgency — \"{it_a.quote}\" vs \"{it_b.quote}\".",
                    it_a,
                    it_b,
                )
            elif tok_a and tok_b and tok_a != tok_b:
                rel_vs_cal = (tok_a.startswith("days:") and tok_b.startswith("date:")) or (
                    tok_b.startswith("days:") and tok_a.startswith("date:")
                )
                msg = (
                    f"relative timeframe vs calendar date — \"{it_a.quote}\" vs \"{it_b.quote}\" (confirm exact target date)."
                    if rel_vs_cal
                    else f"two different deadlines/timeframes stated — \"{it_a.quote}\" vs \"{it_b.quote}\"."
                )
                _add_conflict(
                    "deadline",
                    msg,
                    it_a,
                    it_b,
                    severity="medium" if rel_vs_cal else "high",
                )

    # 3. Budget conflicts
    budget_items = [
        it for it in by_field.get("budget", [])
        if it.status == "confirmed" and not it.negation_detected
    ]
    for i in range(len(budget_items)):
        for j in range(i + 1, len(budget_items)):
            it_a, it_b = budget_items[i], budget_items[j]
            if it_a.quote_span and it_b.quote_span and it_a.quote_span.source == it_b.quote_span.source and it_a.quote_span.start == it_b.quote_span.start:
                continue
            if _different_deliverables(it_a, it_b):
                continue
            v_a = it_a.normalized_value if it_a.normalized_value is not None else _extract_money_value(it_a.quote or "")
            v_b = it_b.normalized_value if it_b.normalized_value is not None else _extract_money_value(it_b.quote or "")
            if v_a and v_b and abs(v_a - v_b) > 1e-6:
                _add_conflict(
                    "budget",
                    f"different budget figures stated — \"{it_a.quote}\" vs \"{it_b.quote}\".",
                    it_a,
                    it_b,
                )

    # 4. Feature inclusion vs exclusion conflict
    feature_items = by_field.get("features", [])
    neg_features = [it for it in feature_items if it.negation_detected]
    pos_features = [it for it in feature_items if not it.negation_detected and it.status == "confirmed"]
    for neg in neg_features:
        for pos in pos_features:
            if features_share_concept(neg.quote or "", pos.quote or ""):
                _add_conflict(
                    "features",
                    f"contradictory feature scope — \"{neg.quote}\" vs \"{pos.quote}\".",
                    neg,
                    pos,
                )

    # 5. Revisions: "unlimited revisions" vs stated number of rounds
    rev_items = by_field.get("revisions", [])
    unlim = [it for it in rev_items if "unlimited" in (it.quote or "").lower()]
    fixed_rev = [it for it in rev_items if it.status == "confirmed" and "unlimited" not in (it.quote or "").lower()]
    for u in unlim:
        for f in fixed_rev:
            _add_conflict(
                "revisions",
                f"unlimited vs capped revisions — \"{u.quote}\" vs \"{f.quote}\".",
                u,
                f,
            )

    # 6. Platform conflicts (e.g. WordPress vs React, or website only vs mobile app)
    plat_items = [it for it in by_field.get("platform_or_stack", []) if not it.negation_detected]
    for i in range(len(plat_items)):
        for j in range(i + 1, len(plat_items)):
            it_a, it_b = plat_items[i], plat_items[j]
            p_a = _canonical_platform(it_a.quote or "")
            p_b = _canonical_platform(it_b.quote or "")
            if p_a == p_b:
                continue
            # Check competing platforms in same category OR WordPress/Wix/Squarespace/Shopify vs React/Vue/Svelte
            same_group = any(p_a in grp and p_b in grp for _, grp in _PLATFORM_GROUPS)
            builder_vs_custom = (
                (p_a in {"wordpress", "wix", "squarespace", "webflow"} and p_b in {"react", "vue", "svelte", "next.js"})
                or (p_b in {"wordpress", "wix", "squarespace", "webflow"} and p_a in {"react", "vue", "svelte", "next.js"})
            )
            if same_group or builder_vs_custom:
                _add_conflict(
                    "platform_or_stack",
                    f"competing platforms mentioned — \"{it_a.quote}\" vs \"{it_b.quote}\".",
                    it_a,
                    it_b,
                    severity="medium",
                )

    # "website only" vs "mobile app"
    pt_items = by_field.get("project_type", [])
    combined_source = f"{request_text or ''}\n{reply_text or ''}".lower()
    if re.search(r"\bwebsite\s+only\b|\bonly\s+(?:a\s+)?website\b", combined_source):
        web_it = next((it for it in pt_items if "web" in (it.quote or "").lower()), None)
        mob_it = next((it for it in pt_items if any(k in (it.quote or "").lower() for k in ("mobile app", "ios", "android"))), None)
        if web_it and mob_it:
            _add_conflict(
                "project_type",
                f"\"website only\" stated alongside \"{mob_it.quote}\".",
                web_it,
                mob_it,
            )

    # 7. Content owner conflicts
    owner_items = by_field.get("content_owner", [])
    for i in range(len(owner_items)):
        for j in range(i + 1, len(owner_items)):
            it_a, it_b = owner_items[i], owner_items[j]
            act_a = _extract_content_actor(it_a.quote or "")
            act_b = _extract_content_actor(it_b.quote or "")
            if act_a and act_b and act_a != act_b:
                _add_conflict(
                    "content_owner",
                    f"conflicting content ownership — \"{it_a.quote}\" vs \"{it_b.quote}\".",
                    it_a,
                    it_b,
                    severity="medium",
                )

    return conflicts
