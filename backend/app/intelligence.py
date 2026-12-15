from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
from .lexicon import FIELD_META
from .schemas import (
    BriefField,
    ConflictItem,
    FieldName,
    ItemStatus,
    QualityCategoryScore,
    QuestionCategoryGroup,
    QuestionItem,
    QuoteSource,
    RedFlag,
    ReviewItem,
    RevisionPolicyStatus,
    RiskItem,
    RiskLevel,
    RiskReport,
    SpamReport,
    TraceabilityEntry,
    UserReviewState,
    VerificationState,
)

_QUESTION_CATEGORY_LABELS: Dict[QuestionCategoryGroup, str] = {
    "must_answer": "Must answer before development",
    "technical": "Technical clarification",
    "design": "Design clarification",
    "business": "Business clarification",
    "optional": "Optional preferences",
}

_IMPACT_BY_FIELD: Dict[str, Tuple[List[str], str, str, str]] = {
    "project_type": (
        ["delivery", "scope_creep", "technical"],
        "Without a clear deliverable format, architecture and tooling cannot be scoped.",
        "Building the wrong artifact (e.g. website instead of native mobile app) causes a full restart.",
        "Confirm the exact deliverable format before starting estimation or design.",
    ),
    "pages_or_scope": (
        ["delivery", "cost", "deadline", "scope_creep"],
        "Page or screen count directly drives design, build hours, and QA effort.",
        "Open-ended scope causes unexpected multi-week delays and unpaid extra work.",
        "Get a concrete list of pages, screens, or deliverables in v1.",
    ),
    "features": (
        ["delivery", "cost", "technical", "misunderstanding"],
        "Functional behavior determines backend, database, auth, and third-party integration effort.",
        "Client expectations and delivered functionality will diverge during review.",
        "List every required v1 action and confirm whether negated items are out of scope.",
    ),
    "deadline": (
        ["deadline", "delivery", "cost"],
        "Launch date sets team capacity, sprint pacing, and whether rush fees apply.",
        "Unstated or urgent phrases like 'ASAP' create missed-deadline disputes.",
        "Confirm an exact calendar target date and external launch driver.",
    ),
    "content_owner": (
        ["deadline", "delivery", "misunderstanding"],
        "Waiting on copy, photos, or brand assets is the #1 blocker in client delivery.",
        "Development stalls near launch or forces extra copywriting/sourcing work.",
        "Agree upfront who writes copy, provides images, and supplies final assets.",
    ),
    "budget": (
        ["cost", "scope_creep", "misunderstanding"],
        "Budget sets the realistic quality bar, tech choices, and feature boundaries.",
        "Hours may go into a proposal the client cannot afford, or cheap expectations clash with effort.",
        "Confirm a numeric budget range or cap before preparing the formal quote.",
    ),
    "visual_style": (
        ["misunderstanding", "scope_creep", "delivery"],
        "Adjectives like 'modern' or 'sleek' mean completely different layouts to different clients.",
        "Design concepts risk rejection cycles and extra unpaid visual redesigns.",
        "Collect 1-2 concrete reference URLs, apps, or brand guidelines.",
    ),
    "revisions": (
        ["cost", "deadline", "scope_creep"],
        "Revision limits protect both timelines and fixed-price profitability.",
        "Unlimited or open-ended tweaks can keep a project open indefinitely.",
        "Cap included revision rounds (e.g. 2 rounds) and specify extra-round rates.",
    ),
    "definition_of_done": (
        ["delivery", "technical", "misunderstanding"],
        "Handoff criteria define when final sign-off and final payment occur.",
        "Unsettled hosting/source expectations cause post-completion disputes.",
        "Agree exact handoff criteria (live domain deploy, source files, test coverage).",
    ),
    "platform_or_stack": (
        ["technical", "cost", "delivery"],
        "Tech stack dictates maintainability, hosting costs, and third-party compatibility.",
        "Conflicting stack assumptions can force costly mid-build rewrites.",
        "Confirm preferred framework, CMS, or target platforms (iOS/Android/Web).",
    ),
}


def extract_enclosing_sentence(text: str, start: int, end: int) -> str:
    """Return the exact enclosing sentence containing [start:end] from source text."""
    if not text or start < 0 or end > len(text) or start >= end:
        return ""
    seps = {".", "!", "?", "\n"}
    s_idx = 0
    for i in range(start - 1, -1, -1):
        if text[i] in seps:
            s_idx = i + 1
            break
    e_idx = len(text)
    for i in range(end, len(text)):
        if text[i] in seps:
            e_idx = i + 1
            break
    return text[s_idx:e_idx].strip()


def _norm_req_signature(field: str, quote: Optional[str], summary: str) -> str:
    txt = (quote or summary or "").lower()
    txt = re.sub(r"[^a-z0-9\s]", " ", txt)
    tokens = [t for t in txt.split() if t not in {"the", "a", "an", "for", "and", "to", "with", "of", "in", "on"}]
    return f"{field}::{' '.join(tokens[:8])}"


def _deliverable_for_field(field: FieldName, project_type_val: str) -> str:
    base = project_type_val.strip() or "Project Deliverable"
    mapping: Dict[str, str] = {
        "project_type": f"Core Artifact ({base})",
        "pages_or_scope": f"Pages & Scope ({base})",
        "features": f"Functional Modules ({base})",
        "visual_style": f"UI / Visual Design ({base})",
        "platform_or_stack": "Technical Architecture & Stack",
        "hosting_or_deployment": "Deployment & Hosting Environment",
        "integrations": "Third-Party Integrations & APIs",
        "deadline": "Delivery Schedule & Milestones",
        "budget": "Commercial Budget & Estimate",
        "content_owner": "Client Content & Asset Handoff",
        "revisions": "Review & Revision Cycles",
        "definition_of_done": "Acceptance & Launch Criteria",
        "target_audience": "Audience & Positioning Context",
        "about_client": "Client Background Context",
    }
    return mapping.get(field, base)


def build_traceability(
    items: List[ReviewItem],
    request_text: str,
    reply_sources: Dict[QuoteSource, str],
    brief: List[BriefField],
    previous_traceability: Optional[List[TraceabilityEntry]] = None,
) -> List[TraceabilityEntry]:
    """Build per-requirement traceability records, keeping REQ IDs stable across edits and matched replies."""
    brief_map: Dict[str, BriefField] = {bf.field: bf for bf in brief}
    all_texts: Dict[QuoteSource, str] = {"request": request_text, **reply_sources}
    project_type_val = brief_map.get("project_type").value if brief_map.get("project_type") else ""
    entries: List[TraceabilityEntry] = []
    seen_sigs: Dict[str, str] = {}

    prev_by_item_id: Dict[str, str] = {}
    prev_missing_by_field: Dict[str, str] = {}
    prev_unclear_by_field: Dict[str, str] = {}
    max_seq = 0
    for ptr in previous_traceability or []:
        m_num = re.search(r"REQ-(\d+)", ptr.req_code or "")
        if m_num:
            max_seq = max(max_seq, int(m_num.group(1)))
        prev_by_item_id[ptr.item_id] = ptr.req_code
        if ptr.item_id.startswith("missing-"):
            prev_missing_by_field[ptr.field] = ptr.req_code
        elif ptr.classification in ("unclear", "assumption"):
            prev_unclear_by_field.setdefault(ptr.field, ptr.req_code)

    active_ids = {it.id for it in items}
    assigned_codes: Dict[int, str] = {}
    used_codes: set[str] = set()

    # Pass 1: preserve exact item_id or resolved previous requirement slot matches
    for idx, it in enumerate(items):
        code = prev_by_item_id.get(it.id)
        if not code and it.quote_span and it.quote_span.source != "request":
            if f"missing-{it.field}" not in active_ids and it.field in prev_missing_by_field:
                cand = prev_missing_by_field[it.field]
                if cand not in used_codes:
                    code = cand
            elif it.field in prev_unclear_by_field and prev_unclear_by_field[it.field] not in used_codes:
                code = prev_unclear_by_field[it.field]
        if code and code not in used_codes:
            assigned_codes[idx] = code
            used_codes.add(code)

    # Pass 2: assign sequential codes (continuing above previous max_seq) only to new items
    next_seq = max_seq + 1 if previous_traceability else 1
    for idx, _it in enumerate(items):
        if idx in assigned_codes:
            continue
        while f"REQ-{next_seq:03d}" in used_codes:
            next_seq += 1
        code = f"REQ-{next_seq:03d}"
        assigned_codes[idx] = code
        used_codes.add(code)
        next_seq += 1

    for idx, it in enumerate(items):
        req_code = assigned_codes[idx]
        src: Optional[QuoteSource] = it.quote_span.source if it.quote_span else None
        src_text = all_texts.get(src, request_text) if src else ""

        if it.quote_span and src_text and it.quote_verified:
            orig_sentence = extract_enclosing_sentence(
                src_text, it.quote_span.start, it.quote_span.end
            ) or it.quote or ""
        elif it.status == "assumption" or not it.quote_verified:
            orig_sentence = "Quote not verified in client message"
        elif it.quote:
            orig_sentence = it.quote
        else:
            orig_sentence = "Not stated in client message"

        if it.status == "missing":
            ver_status: VerificationState = "not_stated"
        elif it.status == "assumption" or not it.quote_verified:
            ver_status = "assumption_unverified"
        elif it.superseded_by is not None:
            ver_status = "superseded"
        elif it.display_status == "needs_check" or it.disagreement:
            ver_status = "conflict_or_disagreement"
        elif it.detected_by == "user" or it.source == "user":
            ver_status = "user_verified"
        else:
            ver_status = "verified_quote"

        if it.detected_by == "user" or it.source == "user":
            usr_status: UserReviewState = (
                "confirmed_by_user" if it.status == "confirmed" else "edited_by_user"
            )
        elif it.needs_user_check or it.status in ("unclear", "assumption", "missing") or it.display_status == "needs_check":
            usr_status = "pending_review"
        else:
            usr_status = "verified_auto"

        bf = brief_map.get(it.field)
        if it.superseded_by:
            final_dec = f"Superseded ({it.note or 'replaced by newer wording'})"
        elif it.resolved_by_reply:
            final_dec = bf.value if (bf and bf.value) else "Resolved by client reply"
        elif it.is_context:
            final_dec = f"Context only: {it.quote or it.summary}"
        elif it.negation_detected:
            final_dec = "Excluded / pending confirmation"
        elif it.status in ("unclear", "assumption"):
            if it.reason_code == "hedged":
                final_dec = "Undecided / possible future scope — to be confirmed"
            elif it.quote and it.quote_verified:
                final_dec = f'To be confirmed — "{it.quote}"'
            else:
                final_dec = "To be confirmed"
        elif bf and bf.value.strip():
            final_dec = bf.value.strip()
        elif bf and bf.unclear_hint:
            final_dec = f"To be confirmed — {bf.unclear_hint}"
        else:
            final_dec = "To be confirmed"

        rationale = (
            it.conflict_reason
            or it.note
            or ("Explicit verbatim evidence matched rule." if it.status == "confirmed" else "Needs confirmation.")
        )

        # Acceptance criteria: only from verified non-conflicting client facts, never invented
        if (
            it.status == "confirmed"
            and it.quote
            and not it.negation_detected
            and it.display_status != "needs_check"
            and it.superseded_by is None
        ):
            acceptance_criteria = f'Delivered & verified against client requirement: "{it.quote}"'
        else:
            acceptance_criteria = "To be confirmed"

        # Duplicate detection on active non-superseded requirements
        is_duplicate = False
        duplicate_of: Optional[str] = None
        if not it.is_context and it.superseded_by is None and it.status != "missing":
            sig = _norm_req_signature(it.field, it.quote, it.summary)
            if sig in seen_sigs:
                is_duplicate = True
                duplicate_of = seen_sigs[sig]
            else:
                seen_sigs[sig] = req_code

        prio = (
            "high"
            if it.display_status == "needs_check"
            or it.negation_detected
            or FIELD_META[it.field].priority == "high"
            else ("low" if FIELD_META[it.field].priority == "low" else "medium")
        )

        entries.append(
            TraceabilityEntry(
                id=f"tr-{it.id}",
                req_code=req_code,
                item_id=it.id,
                field=it.field,
                field_label=it.field_label,
                related_deliverable=_deliverable_for_field(it.field, project_type_val),
                priority_level=prio,
                acceptance_criteria=acceptance_criteria,
                original_sentence=orig_sentence,
                extracted_requirement=(
                    "Performance requirement (needs measurable metrics)"
                    if it.rule_id == "VAGUE_PERFORMANCE"
                    else it.summary
                ),
                classification=it.status,
                supporting_evidence=it.quote if it.quote_verified else None,
                source=src,
                span_start=it.quote_span.start if it.quote_span else None,
                span_end=it.quote_span.end if it.quote_span else None,
                verification_status=ver_status,
                user_review_status=usr_status,
                final_decision=final_dec,
                rationale=rationale,
                is_duplicate=is_duplicate,
                duplicate_of=duplicate_of,
            )
        )
    return entries


def build_risk_report(
    items: List[ReviewItem],
    conflicts: List[ConflictItem],
    red_flags: List[RedFlag],
    spam_report: SpamReport,
    questions: List[QuestionItem],
) -> RiskReport:
    """Assess unresolved requirements, conflicts, red flags, and spam across delivery/risk dimensions."""
    q_by_field: Dict[str, str] = {}
    q_text_by_field: Dict[str, str] = {}
    q_text_by_id: Dict[str, str] = {}
    for q in questions:
        q_by_field.setdefault(q.field, q.id)
        q_text_by_field.setdefault(q.field, q.question)
        q_text_by_id[q.id] = q.question

    risks: List[RiskItem] = []

    # 1. Conflicts -> Critical risks
    for c in conflicts:
        cq_id = f"q-{c.id}"
        cq_txt = q_text_by_id.get(cq_id) or f'Could you confirm which is intended for {c.field_label.lower()}: "{c.quote_a}" or "{c.quote_b}"?'
        ev = f'"{c.quote_a}" vs "{c.quote_b}"'
        risks.append(
            RiskItem(
                id=f"risk-{c.id}",
                title=f"Contradictory {c.field_label.lower()}",
                description=c.summary,
                field=c.field,
                field_label=c.field_label,
                severity="critical",
                impact_areas=["delivery", "cost", "deadline", "misunderstanding"],
                evidence=ev,
                quote=ev,
                source=c.span_a.source,
                what_is_missing_or_unclear=c.summary,
                why_important="Conflicting statements cannot both be true during implementation.",
                potential_consequence="Team may build the wrong scope or deliver on an impossible schedule.",
                recommended_action=f'Ask the client to confirm "{c.quote_a}" vs "{c.quote_b}" before kickoff.',
                suggested_question=cq_txt,
                related_question_id=cq_id,
            )
        )

    # 2. Spam / Scam signals -> Critical / High
    for idx, sig in enumerate(spam_report.signals, start=1):
        sev: RiskLevel = "critical" if sig.severity == "serious" else "high"
        risks.append(
            RiskItem(
                id=f"risk-spam-{idx}",
                title=f"Suspicious sender signal ({sig.category.replace('_', ' ')})",
                description=sig.reason,
                field="spam_risk",
                field_label="Sender safety",
                severity=sev,
                impact_areas=["cost", "misunderstanding"],
                evidence=f'"{sig.quote}"',
                quote=sig.quote,
                source=sig.quote_span.source,
                what_is_missing_or_unclear=f'Message contains suspicious phrase "{sig.quote}".',
                why_important=sig.reason,
                potential_consequence="High risk of check/overpayment fraud, phishing, or wasted effort.",
                recommended_action="Do not click untrusted links or accept check overpayments; verify identity independently.",
                suggested_question="Can you verify your company domain and agree to standard platform milestone escrow?",
            )
        )

    # 3. Red flags -> Critical or High
    for idx, rf in enumerate(red_flags, start=1):
        sev = "critical" if rf.severity == "serious" else "high"
        rf_field = rf.field or "features"
        meta = FIELD_META[rf_field]
        areas, why_imp, conseq, action = _IMPACT_BY_FIELD.get(
            rf_field,
            (
                ["scope_creep", "cost"],
                rf.reason,
                "Scope creep and disputed expectations after work begins.",
                "Lock concrete boundaries before quoting.",
            ),
        )
        rq_id = rf.related_question_id or q_by_field.get(rf_field)
        rq_txt = (q_text_by_id.get(rq_id) if rq_id else None) or q_text_by_field.get(rf_field) or meta.missing_question
        risks.append(
            RiskItem(
                id=f"risk-rf-{idx}",
                title=f"Commercial/scope red flag: \"{rf.phrase}\"",
                description=f'Open-ended or risky client wording "{rf.phrase}": {rf.reason}',
                field=rf_field,
                field_label=meta.label,
                severity=sev,
                impact_areas=areas,
                evidence=f'"{rf.phrase}"',
                quote=rf.phrase,
                source=rf.quote_span.source,
                what_is_missing_or_unclear=f'Open-ended or risky phrase "{rf.phrase}" ({rf.reason})',
                why_important=why_imp,
                potential_consequence=conseq,
                recommended_action=action,
                suggested_question=rq_txt,
                related_question_id=rq_id,
            )
        )

    # 4. Active Missing & Unclear items (dedup by field)
    confirmed_fields = {
        it.field
        for it in items
        if it.superseded_by is None
        and not it.resolved_by_reply
        and it.status == "confirmed"
        and not it.negation_detected
        and it.display_status != "needs_check"
    }
    seen_fields: set[str] = {c.field for c in conflicts}
    high_fields = {"project_type", "pages_or_scope", "features", "deadline", "content_owner", "budget"}
    medium_fields = {"visual_style", "definition_of_done", "platform_or_stack", "integrations", "hosting_or_deployment"}

    for it in items:
        if it.superseded_by is not None or it.resolved_by_reply or it.is_context:
            continue
        if it.status == "confirmed" and not it.negation_detected and it.display_status != "needs_check":
            continue
        if (
            it.field in confirmed_fields
            and not it.negation_detected
            and not it.disagreement
            and it.reason_code != "hedged"
            and it.rule_id != "VAGUE_PERFORMANCE"
        ):
            continue
        if it.field in seen_fields:
            continue
        seen_fields.add(it.field)

        if it.quote and any(
            r.field == it.field and r.quote and it.quote.lower() in r.quote.lower()
            for r in risks
        ):
            continue

        if it.negation_detected or it.disagreement or it.field in high_fields:
            sev = "high"
        elif it.field in medium_fields or (it.field == "revisions" and it.status != "missing"):
            sev = "medium"
        else:
            sev = "low"

        areas, why_imp, conseq, action = _IMPACT_BY_FIELD.get(
            it.field,
            (
                ["delivery", "misunderstanding"],
                "Clear expectations help keep the quote accurate.",
                "Ambiguity may require re-scoping later.",
                f"Confirm {it.field_label.lower()} with the client.",
            ),
        )
        if it.status == "assumption":
            what_txt = it.note or f"{it.field_label} was suggested without a verified verbatim quote (quote not verified)."
            ev_txt = "Quote not verified — unverified assumption"
        elif not it.quote_verified:
            what_txt = it.note or f"{it.field_label} has an unverified candidate quote (quote not verified)."
            ev_txt = "Quote not verified"
        elif it.quote and it.quote_verified:
            what_txt = f'Client wrote "{it.quote}" ({it.note or "subjective or ambiguous"})'
            ev_txt = f'"{it.quote}"'
        else:
            what_txt = it.note or f"{it.field_label} was not mentioned in the client request."
            ev_txt = "Not stated in client request"
        sq_id = q_by_field.get(it.field)
        sq_txt = q_text_by_field.get(it.field) or FIELD_META[it.field].missing_question
        title_txt = (
            "Performance requirement — needs measurable metrics"
            if it.rule_id == "VAGUE_PERFORMANCE"
            else f"{it.field_label} — {'negated/excluded' if it.negation_detected else it.status}"
        )
        risks.append(
            RiskItem(
                id=f"risk-{it.id}",
                title=title_txt,
                description=what_txt,
                field=it.field,
                field_label=it.field_label,
                severity=sev,
                impact_areas=areas,
                evidence=ev_txt,
                quote=it.quote if it.quote_verified else None,
                source=it.quote_span.source if it.quote_span else None,
                what_is_missing_or_unclear=what_txt,
                why_important=why_imp,
                potential_consequence=conseq,
                recommended_action=action,
                suggested_question=sq_txt,
                related_question_id=sq_id,
            )
        )

    # 5. Explicitly flag missing technical specs / unclarified integrations / missing acceptance criteria if absent
    extra_checks: List[Tuple[FieldName, RiskLevel, str, str, str, str, str]] = [
        (
            "platform_or_stack",
            "medium",
            "Missing technical specifications",
            "No target platform, framework, CMS, or hosting stack is confirmed.",
            "Architecture and third-party dependencies affect licensing and build effort.",
            "Technical assumptions during build may conflict with client IT policies.",
            "Confirm preferred tech stack and hosting target before quoting.",
        ),
        (
            "definition_of_done",
            "medium",
            "Unclear acceptance criteria",
            "No concrete acceptance tests, launch sign-off criteria, or handoff definition stated.",
            "Acceptance criteria prevent endless final sign-off disputes.",
            "Launch and final milestone payment can stall on subjective quality arguments.",
            "Define concrete launch, responsiveness, and handoff checks in writing.",
        ),
    ]
    for f_name, r_sev, r_title, r_desc, r_imp, r_cons, r_act in extra_checks:
        if f_name not in confirmed_fields and f_name not in seen_fields:
            seen_fields.add(f_name)
            sq_id = q_by_field.get(f_name)
            sq_txt = q_text_by_field.get(f_name) or FIELD_META[f_name].missing_question
            risks.append(
                RiskItem(
                    id=f"risk-gap-{f_name}",
                    title=r_title,
                    description=r_desc,
                    field=f_name,
                    field_label=FIELD_META[f_name].label,
                    severity=r_sev,
                    impact_areas=["technical", "delivery", "misunderstanding"],
                    evidence="Not stated in client request",
                    quote=None,
                    source=None,
                    what_is_missing_or_unclear=r_desc,
                    why_important=r_imp,
                    potential_consequence=r_cons,
                    recommended_action=r_act,
                    suggested_question=sq_txt,
                    related_question_id=sq_id,
                )
            )

    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    risks.sort(key=lambda r: sev_rank.get(r.severity, 3))

    crit_cnt = sum(1 for r in risks if r.severity == "critical")
    high_cnt = sum(1 for r in risks if r.severity == "high")
    med_cnt = sum(1 for r in risks if r.severity == "medium")
    low_cnt = sum(1 for r in risks if r.severity == "low")

    overall: RiskLevel = (
        "critical"
        if crit_cnt > 0
        else "high"
        if high_cnt > 0
        else "medium"
        if med_cnt > 0
        else "low"
    )
    if not risks:
        summary = "Low risk — core scope, responsibilities, and constraints are verified."
    else:
        parts = []
        if crit_cnt:
            parts.append(f"{crit_cnt} critical")
        if high_cnt:
            parts.append(f"{high_cnt} high")
        if med_cnt:
            parts.append(f"{med_cnt} medium")
        if low_cnt:
            parts.append(f"{low_cnt} low")
        summary = f"Overall {overall} risk ({', '.join(parts)}) across {len(risks)} unresolved item{'s' if len(risks) != 1 else ''}."

    active_rev_items = [
        it
        for it in items
        if it.field == "revisions" and it.superseded_by is None and not it.resolved_by_reply
    ]
    has_unlim_rev = any(
        rf.field == "revisions" and ("unlimited" in rf.phrase.lower() or "as many" in rf.phrase.lower())
        for rf in red_flags
    ) or any(
        it.status != "missing"
        and it.quote
        and ("unlimited" in it.quote.lower() or "as many" in it.quote.lower())
        for it in active_rev_items
    )
    if any(
        it.status == "confirmed"
        and not it.negation_detected
        and it.display_status != "needs_check"
        and "unlimited" not in (it.quote or "").lower()
        for it in active_rev_items
    ):
        rev_policy: RevisionPolicyStatus = "explicit_cap"
    elif has_unlim_rev:
        rev_policy = "unlimited"
    elif any(it.status in ("unclear", "assumption") or it.display_status == "needs_check" for it in active_rev_items):
        rev_policy = "ambiguous"
    else:
        rev_policy = "not_mentioned"

    return RiskReport(
        overall_risk=overall,
        critical_count=crit_cnt,
        high_count=high_cnt,
        medium_count=med_cnt,
        low_count=low_cnt,
        revision_policy=rev_policy,
        summary=summary,
        items=risks,
    )


def enrich_questions_2_0(questions: List[QuestionItem]) -> None:
    """Assign 5 semantic Smart Question Generator 2.0 categories, related requirement, and potential impact."""
    for q in questions:
        cat: QuestionCategoryGroup
        if q.id.startswith("q-conflict") or q.id.startswith("q-corr") or q.id.startswith("q-rf-") or q.priority == "high" and q.field in ("pages_or_scope", "project_type"):
            cat = "must_answer"
        elif q.field == "visual_style":
            cat = "design"
        elif q.field in ("platform_or_stack", "hosting_or_deployment", "integrations", "definition_of_done") or (
            q.field == "features" and q.basis_quote and any(k in q.basis_quote.lower() for k in ("uber", "api", "login", "account", "payment"))
        ):
            cat = "technical"
        elif q.field in ("budget", "deadline", "content_owner", "revisions"):
            cat = "business" if q.priority != "low" else "optional"
        elif q.priority == "low":
            cat = "optional"
        elif q.field == "features":
            cat = "must_answer"
        else:
            cat = "business"

        q.category_group = cat
        q.category_label = _QUESTION_CATEGORY_LABELS[cat]
        q.related_requirement = (
            f'{q.field_label}: "{q.basis_quote}"' if q.basis_quote else q.field_label
        )
        _areas, _why, conseq, _act = _IMPACT_BY_FIELD.get(
            q.field,
            (["delivery"], "", "Scope or schedule ambiguity if left unanswered.", ""),
        )
        q.potential_impact = conseq


def compute_quality_categories(
    items: List[ReviewItem],
    conflicts: List[ConflictItem],
) -> Tuple[List[QualityCategoryScore], List[str], List[str], List[str]]:
    """
    Compute 5 evidence-backed quality categories totaling 100 pts:
    Requirements clarity (25), Deliverables completeness (25), Timeline clarity (20),
    Technical specifications (15), Responsibilities (15).
    """
    status_by_field: Dict[str, ItemStatus] = {}
    quote_by_field: Dict[str, str] = {}
    for it in items:
        if it.is_context or it.category == "context" or it.superseded_by is not None or it.resolved_by_reply:
            continue
        eff: ItemStatus = "unclear" if it.display_status == "needs_check" else it.status
        cur = status_by_field.get(it.field)
        if eff == "confirmed" and not it.negation_detected:
            status_by_field[it.field] = "confirmed"
            if it.quote:
                quote_by_field[it.field] = it.quote
        elif eff == "unclear" and cur != "confirmed":
            status_by_field[it.field] = "unclear"
            if it.quote and it.field not in quote_by_field:
                quote_by_field[it.field] = it.quote
        elif eff == "assumption" and cur not in ("confirmed", "unclear"):
            status_by_field[it.field] = "assumption"
        elif cur is None:
            status_by_field[it.field] = eff

    def _avg_ratio(fields: List[FieldName], default_if_absent: float = 0.0) -> Tuple[float, List[str], List[str]]:
        ratios: List[float] = []
        miss: List[str] = []
        uncl: List[str] = []
        for f in fields:
            st = status_by_field.get(f)
            lbl = FIELD_META[f].label
            if st == "confirmed":
                ratios.append(1.0)
            elif st == "unclear":
                ratios.append(0.4)
                q = quote_by_field.get(f)
                uncl.append(f'{lbl} ("{q}")' if q else lbl)
            elif st == "assumption":
                ratios.append(0.2)
                uncl.append(f"{lbl} (assumption — quote not verified)")
            elif st == "missing":
                ratios.append(0.0)
                miss.append(lbl)
            else:
                ratios.append(default_if_absent)
        avg = sum(ratios) / len(ratios) if ratios else 0.0
        return avg, miss, uncl

    specs: List[Tuple[str, str, int, List[FieldName], str]] = [
        ("requirements_clarity", "Requirement clarity", 20, ["features", "visual_style"], "Confirm required v1 features and share style examples."),
        ("completeness", "Completeness of project info", 15, ["project_type", "platform_or_stack", "integrations"], "Confirm deliverable type, target stack, and third-party dependencies."),
        ("deliverables_completeness", "Availability of deliverables", 15, ["project_type", "pages_or_scope", "features"], "Confirm concrete pages, screens, and deliverable list."),
        ("deadline_clarity", "Deadline clarity", 15, ["deadline"], "Agree an exact delivery date instead of open-ended urgency."),
        ("budget_clarity", "Budget clarity", 15, ["budget"], "Confirm a numeric budget range or cap before preparing the formal quote."),
        ("responsibilities", "Responsibility assignment", 10, ["content_owner"], "Confirm who provides copy, photos, and domain assets."),
        ("acceptance_criteria", "Acceptance criteria", 10, ["definition_of_done", "revisions"], "Define launch handoff checks and revision round limits."),
    ]

    categories: List[QualityCategoryScore] = []
    all_missing: List[str] = []
    all_unclear: List[str] = []
    all_suggestions: List[str] = []

    conflict_fields = {c.field for c in conflicts}
    for cat_key, label, weight, f_list, tip in specs:
        ratio, miss, uncl = _avg_ratio(f_list, default_if_absent=0.0)
        # Apply conflict clarity deduction only when conflict affects this category
        if conflict_fields & set(f_list):
            ratio = max(0.0, ratio - 0.25)
        earned = round(weight * ratio, 1)
        st: ItemStatus = (
            "confirmed"
            if ratio >= 0.85
            else "unclear"
            if ratio >= 0.35
            else "assumption"
            if ratio > 0.0
            else "missing"
        )
        pct = round((earned / weight) * 100)
        expl = f"{earned:g}/{weight} pts ({pct}%) based strictly on verified client quotes."
        if conflict_fields & set(f_list):
            expl += " Reduced by unresolved conflict."
        categories.append(
            QualityCategoryScore(
                category=cat_key,
                label=label,
                weight=weight,
                earned=earned,
                status=st,
                explanation=expl,
                impact_summary=f"Accounts for {weight}% of total brief quality.",
                missing_items=miss,
                unclear_items=uncl,
                suggestion=tip if st != "confirmed" else None,
            )
        )
        all_missing.extend(miss)
        all_unclear.extend(uncl)
        if st != "confirmed":
            all_suggestions.append(tip)

    return categories, all_missing, all_unclear, all_suggestions
