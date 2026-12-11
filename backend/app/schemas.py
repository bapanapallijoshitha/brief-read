from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_REQUEST_LENGTH = 15000
MAX_REPLY_LENGTH = 10000

Category = Literal[
    "deliverable",
    "feature",
    "constraint",
    "date",
    "responsibility",
    "budget",
    "context",
]

FieldName = Literal[
    "project_type",
    "pages_or_scope",
    "features",
    "platform_or_stack",
    "hosting_or_deployment",
    "visual_style",
    "deadline",
    "budget",
    "content_owner",
    "revisions",
    "definition_of_done",
    "target_audience",
    "integrations",
    "about_client",
]

ReasonCode = Literal[
    "explicit",
    "vague_term",
    "hedged",
    "negated",
    "missing_value",
    "reference_only",
    "context_only",
    "disagreement",
]

LLMReasonCode = Literal[
    "explicit",
    "vague_term",
    "hedged",
    "negated",
    "missing_value",
    "reference_only",
]

ConfidenceLevel = Literal["high", "medium", "check"]
ItemSource = Literal["rules", "model", "both", "user"]

ItemStatus = Literal["confirmed", "assumption", "unclear", "missing"]
DisplayStatus = Literal[
    "confirmed",
    "assumption",
    "unclear",
    "missing",
    "needs_check",
    "superseded",
    "resolved_by_reply",
]
QuoteSource = Literal["request", "reply", "reply_1", "reply_2", "reply_3"]
DetectedBy = Literal["rules", "llm", "both", "user"]
ChangeType = Literal["new", "resolved", "clarified", "updated", "unchanged"]
AnalysisMode = Literal["hybrid", "rules_only", "hybrid_fallback"]
ProviderName = Literal["groq", "gemini", "basic"]
FallbackCode = Literal[
    "no_key",
    "disabled",
    "timeout",
    "rate_limited",
    "quota_exhausted",
    "service_unavailable",
    "invalid_request",
    "auth",
    "model_unavailable",
    "bad_json",
    "other",
]


class QuoteSpan(BaseModel):
    start: int
    end: int
    source: QuoteSource
    text: str


class ReviewItem(BaseModel):
    id: str
    category: Category
    field: FieldName
    field_label: str
    status: ItemStatus
    summary: str
    quote: Optional[str] = None
    quote_span: Optional[QuoteSpan] = None
    detected_by: DetectedBy = "rules"
    source: ItemSource = "rules"
    rule_id: Optional[str] = None
    reason_code: Optional[ReasonCode] = None
    cue_word: Optional[str] = None
    confidence: ConfidenceLevel = "medium"
    is_context: bool = False
    deliverable_group: Optional[str] = None
    normalized_value: Optional[float] = None
    normalized_unit: Optional[str] = None
    normalized_display: Optional[str] = None
    quote_verified: bool = True
    quote_flag: Optional[str] = None
    speaker: Optional[str] = None
    turn_index: Optional[int] = None
    is_quoted: bool = False
    superseded_by: Optional[str] = None
    correction_cue: Optional[str] = None
    display_status: DisplayStatus = "unclear"
    conflict_reason: Optional[str] = None
    ambiguous_correction: bool = False
    resolved_by_reply: bool = False
    resolved_by_item_id: Optional[str] = None
    previous_quote: Optional[str] = None
    note: Optional[str] = None
    negation_detected: bool = False
    disagreement: bool = False
    needs_user_check: bool = False
    change_type: Optional[ChangeType] = None
    previous_status: Optional[ItemStatus] = None
    original_status: Optional[ItemStatus] = None
    original_summary: Optional[str] = None
    original_quote: Optional[str] = None
    original_detected_by: Optional[DetectedBy] = None


class ConflictItem(BaseModel):
    id: str
    field: FieldName
    field_label: str
    summary: str
    quote_a: str
    span_a: QuoteSpan
    quote_b: str
    span_b: QuoteSpan
    severity: Literal["high", "medium"] = "high"


RedFlagSeverity = Literal["info", "warning", "serious"]


class BriefField(BaseModel):
    field: str
    label: str
    value: str
    status: Literal["confirmed", "to_be_confirmed"]
    quotes: List[str] = Field(default_factory=list)
    normalized_display: Optional[str] = None
    unclear_hint: Optional[str] = None
    unclear_quote: Optional[str] = None
    section: Optional[str] = None
    edited_by_user: bool = False


class ChecklistItem(BaseModel):
    id: str
    text: str
    checked: bool = False
    quote: Optional[str] = None
    source: Optional[QuoteSource] = None
    status: Literal["confirmed", "to_confirm"]
    field: Optional[str] = None
    reason: Optional[str] = None
    impact: Optional[Literal["high", "medium", "low"]] = None


QuestionCategoryGroup = Literal[
    "must_answer",
    "technical",
    "design",
    "business",
    "optional",
]


class QuestionItem(BaseModel):
    id: str
    field: FieldName
    field_label: str
    priority: Literal["high", "medium", "low"]
    rank: int
    question: str
    reason: str
    basis_quote: Optional[str] = None
    answered_by_reply: bool = False
    resolved_quote: Optional[str] = None
    resolved_source: Optional[QuoteSource] = None
    category_group: QuestionCategoryGroup = "must_answer"
    category_label: str = "Must answer before development"
    related_requirement: Optional[str] = None
    potential_impact: Optional[str] = None


class ReplyDiffRow(BaseModel):
    field: FieldName
    field_label: str
    previous_status: ItemStatus
    new_status: ItemStatus
    source: Optional[QuoteSource] = None
    previous_quote: Optional[str] = None
    quote: Optional[str] = None
    changed: bool = False


class ReplySummaryStats(BaseModel):
    resolved_count: int = 0
    changed_count: int = 0
    new_unclear_count: int = 0
    still_open_count: int = 0
    answered_questions_count: int = 0
    summary_text: str = ""


class QuestionTemplateParts(BaseModel):
    intro: str
    outro: str
    item_separator: str
    empty_text: str


class RedFlag(BaseModel):
    phrase: str
    quote_span: QuoteSpan
    reason: str
    severity: RedFlagSeverity = "warning"
    field: Optional[FieldName] = None
    rule_id: Optional[str] = None
    related_question_id: Optional[str] = None


class ReadinessBreakdownItem(BaseModel):
    field: str
    label: str
    weight: int
    earned: float
    status: ItemStatus


class QualityCategoryScore(BaseModel):
    category: str
    label: str
    weight: int
    earned: float
    status: ItemStatus
    explanation: str
    impact_summary: str
    missing_items: List[str] = Field(default_factory=list)
    unclear_items: List[str] = Field(default_factory=list)
    suggestion: Optional[str] = None


class ReadinessScore(BaseModel):
    score: int
    max_score: int = 100
    grade_label: str
    formula_summary: str
    penalties: List[str] = Field(default_factory=list)
    breakdown: List[ReadinessBreakdownItem] = Field(default_factory=list)
    quality_categories: List[QualityCategoryScore] = Field(default_factory=list)
    missing_summary: List[str] = Field(default_factory=list)
    unclear_summary: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    previous_score: Optional[int] = None
    score_delta: Optional[int] = None
    delta_summary: Optional[str] = None
    delta_reasons: List[str] = Field(default_factory=list)


class VerificationStats(BaseModel):
    llm_attempted: bool = False
    llm_succeeded: bool = False
    llm_raw_items: int = 0
    llm_verified_items: int = 0
    llm_dropped_unverified: int = 0
    dropped_quotes: List[str] = Field(default_factory=list)
    analysis_mode: AnalysisMode = "rules_only"
    provider: ProviderName = "basic"
    model_name: Optional[str] = None
    fallback_used: bool = False
    attempted_providers: List[str] = Field(default_factory=list)
    fallback_code: Optional[FallbackCode] = None
    fallback_reason: Optional[str] = None


class EvidenceSummary(BaseModel):
    rules_only: int = 0
    model_only: int = 0
    both: int = 0
    discarded_unverified: int = 0
    disagreements: int = 0
    provider: ProviderName = "basic"
    model_name: Optional[str] = None
    prompt_version: str = "v3"
    latency_ms: int = 0


class LanguageNotice(BaseModel):
    is_english_likely: bool = True
    confidence: Literal["high", "low"] = "high"
    message: Optional[str] = None


class LLMExtractedItem(BaseModel):
    category: Category = Field(description="Category of the extracted point.")
    field: FieldName = Field(description="Fixed field name from the allowed list.")
    status: Literal["confirmed", "unclear"] = Field(
        description="confirmed if explicit and actionable; unclear if vague, ambiguous, hedged, or negated."
    )
    quote: str = Field(
        description="Exact verbatim substring copied from the client's message."
    )
    reason_code: LLMReasonCode = Field(
        default="explicit",
        description="Enumerated reason code classifying why this item has this status.",
    )
    cue_word: Optional[str] = Field(
        default=None,
        max_length=40,
        description="Exact cue word or short phrase (negation, hedge, or vague term) if applicable.",
    )
    summary: Optional[str] = Field(
        default=None,
        description="Deprecated optional field kept only for mock test compatibility; ignored in outputs.",
    )
    note: Optional[str] = Field(
        default=None,
        description="Deprecated optional field kept only for mock test compatibility; ignored in outputs.",
    )


class LLMStrictItem(BaseModel):
    category: Category = Field(description="Category of the extracted point.")
    field: FieldName = Field(description="Fixed field name from the allowed list.")
    status: Literal["confirmed", "unclear"] = Field(
        description="confirmed if explicit and actionable; unclear if vague, ambiguous, hedged, or negated."
    )
    quote: str = Field(
        description="Exact verbatim substring copied from the client's message."
    )
    reason_code: LLMReasonCode = Field(
        description="Enumerated reason code: explicit, vague_term, hedged, negated, missing_value, or reference_only."
    )
    cue_word: Optional[str] = Field(
        default=None,
        description="Exact trigger word or short phrase if vague, hedged, negated, or reference_only.",
    )


class LLMStrictEnvelope(BaseModel):
    items: List[LLMStrictItem] = Field(default_factory=list)


class LLMExtractionEnvelope(BaseModel):
    items: List[LLMExtractedItem] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_text: str = Field(..., min_length=1, max_length=MAX_REQUEST_LENGTH)
    reply_text: Optional[str] = Field(default=None, max_length=MAX_REPLY_LENGTH)
    replies: List[str] = Field(default_factory=list, max_length=3)
    use_llm: bool = True
    previous_analysis: Optional["AnalyzeResponse"] = None

    @field_validator("replies")
    @classmethod
    def _validate_replies_lengths(cls, values: List[str]) -> List[str]:
        for idx, val in enumerate(values):
            if len(val) > MAX_REPLY_LENGTH:
                raise ValueError(f"Reply {idx + 1} exceeds maximum length of {MAX_REPLY_LENGTH} characters.")
        return values


class RecomputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_text: str = Field(..., min_length=1, max_length=MAX_REQUEST_LENGTH)
    reply_text: Optional[str] = Field(default=None, max_length=MAX_REPLY_LENGTH)
    replies: List[str] = Field(default_factory=list, max_length=3)
    items: List[ReviewItem]
    conflicts: List[ConflictItem] = Field(default_factory=list)
    dismissed_conflict_ids: List[str] = Field(default_factory=list)
    red_flags: List[RedFlag] = Field(default_factory=list)
    spam_report: Optional["SpamReport"] = None
    verification: Optional[VerificationStats] = None
    previous_analysis: Optional["AnalyzeResponse"] = None


SpamCategory = Literal["payment_scam", "phishing_link", "off_platform_bait", "bulk_seo_spam", "gibberish"]
SpamRiskLevel = Literal["none", "low", "high"]


class SpamSignal(BaseModel):
    rule_id: str
    category: SpamCategory
    quote: str
    quote_span: QuoteSpan
    reason: str
    severity: Literal["warning", "serious"] = "warning"


class SpamReport(BaseModel):
    is_spam_likely: bool = False
    risk_level: SpamRiskLevel = "none"
    score: int = 0
    signals: List[SpamSignal] = Field(default_factory=list)
    summary: str = "No spam or scam indicators detected."


RiskLevel = Literal["critical", "high", "medium", "low"]
RevisionPolicyStatus = Literal["explicit_cap", "unlimited", "ambiguous", "not_mentioned"]
VerificationState = Literal[
    "verified_quote",
    "assumption_unverified",
    "not_stated",
    "conflict_or_disagreement",
    "superseded",
    "user_verified",
]
UserReviewState = Literal["confirmed_by_user", "edited_by_user", "pending_review", "verified_auto"]


class TraceabilityEntry(BaseModel):
    id: str
    req_code: str = "REQ-001"
    item_id: str
    field: FieldName
    field_label: str
    related_deliverable: str = "General deliverable"
    priority_level: Literal["high", "medium", "low"] = "medium"
    acceptance_criteria: str = "To be confirmed"
    original_sentence: str
    extracted_requirement: str
    classification: ItemStatus
    supporting_evidence: Optional[str] = None
    source: Optional[QuoteSource] = None
    span_start: Optional[int] = None
    span_end: Optional[int] = None
    verification_status: VerificationState
    user_review_status: UserReviewState
    final_decision: str
    rationale: str
    is_duplicate: bool = False
    duplicate_of: Optional[str] = None


class RiskItem(BaseModel):
    id: str
    title: str
    description: str = ""
    field: str
    field_label: str
    severity: RiskLevel
    impact_areas: List[str] = Field(default_factory=list)
    evidence: str = "Not stated in client request"
    quote: Optional[str] = None
    source: Optional[QuoteSource] = None
    what_is_missing_or_unclear: str
    why_important: str
    potential_consequence: str
    recommended_action: str
    suggested_question: Optional[str] = None
    related_question_id: Optional[str] = None
    resolved: bool = False


class RiskReport(BaseModel):
    overall_risk: RiskLevel = "low"
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    revision_policy: RevisionPolicyStatus = "not_mentioned"
    summary: str = "No major risks detected."
    items: List[RiskItem] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    normalized_request: str
    normalized_reply: Optional[str] = None
    normalized_replies: List[str] = Field(default_factory=list)
    review_items: List[ReviewItem]
    conflicts: List[ConflictItem]
    brief: List[BriefField]
    checklist_confirmed: List[ChecklistItem]
    checklist_to_confirm: List[ChecklistItem]
    questions: List[QuestionItem]
    resolved_questions: List[QuestionItem] = Field(default_factory=list)
    question_templates: Dict[str, str] = Field(default_factory=dict)
    question_template_parts: Dict[str, QuestionTemplateParts] = Field(default_factory=dict)
    reply_diff: List[ReplyDiffRow] = Field(default_factory=list)
    red_flags: List[RedFlag] = Field(default_factory=list)
    spam_report: SpamReport = Field(default_factory=SpamReport)
    traceability: List[TraceabilityEntry] = Field(default_factory=list)
    risk_report: RiskReport = Field(default_factory=RiskReport)
    readiness: ReadinessScore
    verification: VerificationStats
    evidence: EvidenceSummary = Field(default_factory=EvidenceSummary)
    language_notice: LanguageNotice
    diff_summary: Optional[str] = None
    reply_summary: Optional[ReplySummaryStats] = None
    request_id: Optional[str] = None


ScopeClassification = Literal["in_scope", "new_item", "changes_existing", "unclear"]
ScopeReplyMode = Literal["incremental", "replace"]
ScopeApprovalDecision = Literal["pending_approval", "pending", "approved", "rejected"]
ChangeImpactCategory = Literal[
    "in_scope",
    "new_requirement",
    "modified_requirement",
    "removed_requirement",
    "unclear_change",
]
ScopeChangeLabel = Literal["Added", "Modified", "Removed", "Unchanged", "Unclear change"]


class ScopeCheckItem(BaseModel):
    id: str
    requirement_id: Optional[str] = None
    field: FieldName
    field_label: str
    classification: ScopeClassification
    change_category: ChangeImpactCategory = "new_requirement"
    change_label: ScopeChangeLabel = "Added"
    quote: str
    quote_span: QuoteSpan
    quote_verified: bool = True
    needs_review: bool = False
    related_brief_field: Optional[str] = None
    related_existing_value: Optional[str] = None
    previous_requirement: Optional[str] = None
    updated_requirement: Optional[str] = None
    exact_change: str = ""
    change_reason: Optional[str] = None
    deliverable_impact: str = ""
    potential_risks: List[str] = Field(default_factory=list)
    recommended_action: str = ""
    approval_status: ScopeApprovalDecision = "pending_approval"
    suggested_cost_impact: Optional[str] = None
    suggested_timeline_impact: Optional[str] = None
    affected_tasks: List[str] = Field(default_factory=list)
    suggested_response: str
    reason_code: Optional[ReasonCode] = None


class ScopeCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed_brief: List[BriefField] = Field(default_factory=list)
    new_message: str = Field(..., min_length=1, max_length=MAX_REPLY_LENGTH)
    brief_version: Optional[str] = Field(default=None, max_length=64)
    reply_mode: ScopeReplyMode = "incremental"
    baseline_requirements: List[TraceabilityEntry] = Field(default_factory=list)
    use_llm: bool = False


class ScopeCheckResponse(BaseModel):
    normalized_message: str
    brief_version: Optional[str] = None
    reply_mode: ScopeReplyMode = "incremental"
    items: List[ScopeCheckItem] = Field(default_factory=list)
    in_scope_count: int = 0
    new_item_count: int = 0
    changes_existing_count: int = 0
    removed_count: int = 0
    unclear_count: int = 0
    scope_expansion_detected: bool = False
    clarification_questions: List[str] = Field(default_factory=list)
    overall_impact_summary: str = ""
    suggested_reply: str
    request_id: Optional[str] = None
