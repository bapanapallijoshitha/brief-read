export type Category =
  | "deliverable"
  | "feature"
  | "constraint"
  | "date"
  | "responsibility"
  | "budget"
  | "context";

export type ReasonCode =
  | "explicit"
  | "vague_term"
  | "hedged"
  | "negated"
  | "missing_value"
  | "reference_only"
  | "context_only"
  | "disagreement";

export type ConfidenceLevel = "high" | "medium" | "check";
export type ItemSource = "rules" | "model" | "both" | "user";

export type ProviderName = "groq" | "gemini" | "basic";

export interface EvidenceSummary {
  rules_only: number;
  model_only: number;
  both: number;
  discarded_unverified: number;
  disagreements: number;
  provider?: ProviderName;
  model_name: string | null;
  prompt_version: string;
  latency_ms: number;
}

export type ItemStatus = "confirmed" | "assumption" | "unclear" | "missing";
export type DisplayStatus =
  | "confirmed"
  | "assumption"
  | "unclear"
  | "missing"
  | "needs_check"
  | "superseded"
  | "resolved_by_reply";
export type QuoteSource = "request" | "reply" | "reply_1" | "reply_2" | "reply_3";
export type ChangeType = "new" | "resolved" | "clarified" | "updated" | "unchanged";

export interface QuoteSpan {
  start: number;
  end: number;
  source: QuoteSource;
  text: string;
}

export interface ReviewItem {
  id: string;
  category: Category;
  field: string;
  field_label: string;
  status: ItemStatus;
  summary: string;
  quote: string | null;
  quote_span: QuoteSpan | null;
  detected_by: "rules" | "llm" | "both" | "user";
  source?: ItemSource;
  note: string | null;
  negation_detected: boolean;
  disagreement: boolean;
  needs_user_check: boolean;
  change_type: ChangeType | null;
  previous_status: ItemStatus | null;
  rule_id?: string | null;
  reason_code?: ReasonCode | null;
  cue_word?: string | null;
  confidence?: ConfidenceLevel;
  is_context?: boolean;
  deliverable_group?: string | null;
  normalized_value?: number | null;
  normalized_unit?: string | null;
  normalized_display?: string | null;
  quote_verified?: boolean;
  quote_flag?: string | null;
  speaker?: string | null;
  turn_index?: number | null;
  is_quoted?: boolean;
  superseded_by?: string | null;
  correction_cue?: string | null;
  display_status?: DisplayStatus;
  conflict_reason?: string | null;
  ambiguous_correction?: boolean;
  resolved_by_reply?: boolean;
  resolved_by_item_id?: string | null;
  previous_quote?: string | null;
  // Client-side preservation when edited by user
  original_status?: ItemStatus;
  original_summary?: string;
  original_quote?: string | null;
  original_detected_by?: "rules" | "llm" | "both" | "user";
}

export interface ConflictItem {
  id: string;
  field: string;
  field_label: string;
  summary: string;
  quote_a: string;
  span_a: QuoteSpan;
  quote_b: string;
  span_b: QuoteSpan;
  severity: "high" | "medium";
}

export interface BriefField {
  field: string;
  label: string;
  value: string;
  status: "confirmed" | "to_be_confirmed";
  quotes: string[];
  normalized_display?: string | null;
  unclear_hint?: string | null;
  unclear_quote?: string | null;
  section?: string | null;
  edited_by_user?: boolean;
  approved_change?: boolean;
}

export interface ChecklistItem {
  id: string;
  text: string;
  checked: boolean;
  quote: string | null;
  source: QuoteSource | null;
  status: "confirmed" | "to_confirm";
  field?: string | null;
  reason?: string | null;
  impact?: "high" | "medium" | "low" | null;
}

export type QuestionCategoryGroup =
  | "must_answer"
  | "technical"
  | "design"
  | "business"
  | "optional";

export interface QuestionItem {
  id: string;
  field: string;
  field_label: string;
  priority: "high" | "medium" | "low";
  rank: number;
  question: string;
  reason: string;
  basis_quote: string | null;
  answered_by_reply: boolean;
  resolved_quote?: string | null;
  resolved_source?: QuoteSource | null;
  category_group?: QuestionCategoryGroup;
  category_label?: string;
  related_requirement?: string | null;
  potential_impact?: string | null;
}

export interface QuestionTemplateParts {
  intro: string;
  outro: string;
  item_separator: string;
  empty_text: string;
}

export interface ReplyDiffRow {
  field: string;
  field_label: string;
  previous_status: ItemStatus;
  new_status: ItemStatus;
  source: QuoteSource | null;
  previous_quote?: string | null;
  quote: string | null;
  changed: boolean;
}

export interface ReplySummaryStats {
  resolved_count: number;
  changed_count: number;
  new_unclear_count: number;
  still_open_count: number;
  answered_questions_count: number;
  summary_text: string;
}

export type RedFlagSeverity = "info" | "warning" | "serious";

export interface RedFlag {
  phrase: string;
  quote_span: QuoteSpan;
  reason: string;
  severity?: RedFlagSeverity;
  field?: string | null;
  rule_id?: string | null;
  related_question_id?: string | null;
}

export type SpamCategory =
  | "payment_scam"
  | "phishing_link"
  | "off_platform_bait"
  | "bulk_seo_spam"
  | "gibberish";

export type SpamRiskLevel = "none" | "low" | "high";

export interface SpamSignal {
  rule_id: string;
  category: SpamCategory;
  quote: string;
  quote_span: QuoteSpan;
  reason: string;
  severity: "warning" | "serious";
}

export interface SpamReport {
  is_spam_likely: boolean;
  risk_level: SpamRiskLevel;
  score: number;
  signals: SpamSignal[];
  summary: string;
}

export interface ReadinessBreakdownItem {
  field: string;
  label: string;
  weight: number;
  earned: number;
  status: ItemStatus;
}

export interface QualityCategoryScore {
  category: string;
  label: string;
  weight: number;
  earned: number;
  status: ItemStatus;
  explanation: string;
  impact_summary: string;
  missing_items: string[];
  unclear_items: string[];
  suggestion?: string | null;
}

export interface ReadinessScore {
  score: number;
  max_score: number;
  grade_label: string;
  formula_summary: string;
  penalties: string[];
  breakdown: ReadinessBreakdownItem[];
  quality_categories?: QualityCategoryScore[];
  missing_summary?: string[];
  unclear_summary?: string[];
  suggestions?: string[];
  previous_score?: number | null;
  score_delta?: number | null;
  delta_summary?: string | null;
  delta_reasons?: string[];
}

export type FallbackCode =
  | "no_key"
  | "disabled"
  | "timeout"
  | "rate_limited"
  | "quota_exhausted"
  | "service_unavailable"
  | "invalid_request"
  | "auth"
  | "model_unavailable"
  | "bad_json"
  | "other";

export interface VerificationStats {
  llm_attempted: boolean;
  llm_succeeded: boolean;
  llm_raw_items: number;
  llm_verified_items: number;
  llm_dropped_unverified: number;
  dropped_quotes: string[];
  analysis_mode: "hybrid" | "rules_only" | "hybrid_fallback";
  provider?: ProviderName;
  model_name: string | null;
  fallback_used?: boolean;
  attempted_providers?: string[];
  fallback_code: FallbackCode | null;
  fallback_reason: string | null;
}

export interface LanguageNotice {
  is_english_likely: boolean;
  confidence: "high" | "low";
  message: string | null;
}

export type RiskLevel = "critical" | "high" | "medium" | "low";
export type RevisionPolicyStatus = "explicit_cap" | "unlimited" | "ambiguous" | "not_mentioned";
export type VerificationState =
  | "verified_quote"
  | "assumption_unverified"
  | "not_stated"
  | "conflict_or_disagreement"
  | "superseded"
  | "user_verified";
export type UserReviewState =
  | "confirmed_by_user"
  | "edited_by_user"
  | "pending_review"
  | "verified_auto";

export interface TraceabilityEntry {
  id: string;
  req_code?: string;
  item_id: string;
  field: string;
  field_label: string;
  related_deliverable?: string;
  priority_level?: "high" | "medium" | "low";
  acceptance_criteria?: string;
  original_sentence: string;
  extracted_requirement: string;
  classification: ItemStatus;
  supporting_evidence: string | null;
  source: QuoteSource | null;
  span_start: number | null;
  span_end: number | null;
  verification_status: VerificationState;
  user_review_status: UserReviewState;
  final_decision: string;
  rationale: string;
  is_duplicate?: boolean;
  duplicate_of?: string | null;
}

export interface RiskItem {
  id: string;
  title: string;
  description?: string;
  field: string;
  field_label: string;
  severity: RiskLevel;
  impact_areas: string[];
  evidence?: string;
  quote: string | null;
  source: QuoteSource | null;
  what_is_missing_or_unclear: string;
  why_important: string;
  potential_consequence: string;
  recommended_action: string;
  suggested_question?: string | null;
  related_question_id: string | null;
  resolved?: boolean;
}

export interface RiskReport {
  overall_risk: RiskLevel;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  revision_policy?: RevisionPolicyStatus;
  summary: string;
  items: RiskItem[];
}

export interface AnalyzeResponse {
  normalized_request: string;
  normalized_reply: string | null;
  normalized_replies: string[];
  review_items: ReviewItem[];
  conflicts: ConflictItem[];
  brief: BriefField[];
  checklist_confirmed: ChecklistItem[];
  checklist_to_confirm: ChecklistItem[];
  questions: QuestionItem[];
  resolved_questions: QuestionItem[];
  question_templates: Record<string, string>;
  question_template_parts: Record<string, QuestionTemplateParts>;
  reply_diff: ReplyDiffRow[];
  red_flags: RedFlag[];
  spam_report?: SpamReport;
  traceability?: TraceabilityEntry[];
  risk_report?: RiskReport;
  readiness: ReadinessScore;
  verification: VerificationStats;
  evidence?: EvidenceSummary;
  language_notice: LanguageNotice;
  diff_summary: string | null;
  reply_summary?: ReplySummaryStats | null;
  request_id?: string | null;
}

export interface SamplePreset {
  id: string;
  label: string;
  description?: string;
  request: string;
  reply?: string;
  scopeReply?: string;
}

export type ScopeClassification = "in_scope" | "new_item" | "changes_existing" | "unclear";
export type ScopeReplyMode = "incremental" | "replace";
export type ScopeApprovalDecision = "pending_approval" | "pending" | "approved" | "rejected";
export type ScopeChangeLabel = "Added" | "Modified" | "Removed" | "Unchanged" | "Unclear change";
export type ChangeImpactCategory =
  | "in_scope"
  | "new_requirement"
  | "modified_requirement"
  | "removed_requirement"
  | "unclear_change";

export interface ScopeCheckItem {
  id: string;
  requirement_id?: string | null;
  field: string;
  field_label: string;
  classification: ScopeClassification;
  change_category?: ChangeImpactCategory;
  change_label?: ScopeChangeLabel;
  quote: string;
  quote_span: QuoteSpan;
  quote_verified?: boolean;
  needs_review?: boolean;
  related_brief_field: string | null;
  related_existing_value: string | null;
  previous_requirement?: string | null;
  updated_requirement?: string | null;
  exact_change?: string;
  change_reason?: string | null;
  deliverable_impact?: string;
  potential_risks?: string[];
  recommended_action?: string;
  approval_status?: ScopeApprovalDecision;
  suggested_cost_impact?: string | null;
  suggested_timeline_impact?: string | null;
  affected_tasks?: string[];
  suggested_response: string;
  reason_code?: ReasonCode | null;
}

export interface ScopeCheckResponse {
  normalized_message: string;
  brief_version: string | null;
  reply_mode?: ScopeReplyMode;
  items: ScopeCheckItem[];
  in_scope_count: number;
  new_item_count: number;
  changes_existing_count: number;
  removed_count?: number;
  unclear_count: number;
  scope_expansion_detected?: boolean;
  clarification_questions?: string[];
  overall_impact_summary?: string;
  suggested_reply: string;
  request_id?: string | null;
}

export type ApprovalStatus = "draft" | "approved" | "changes_requested" | "rejected";
export type RequirementApprovalStatus = "pending" | "approved" | "rejected" | "needs_clarification";
export type ScopeItemDecision = "pending" | "approved" | "rejected";

export interface ScopeChangeApprovalRecord {
  decision: ScopeItemDecision;
  updatedAt: string;
}

export interface ScopeDecisionLogEntry {
  itemId: string;
  fieldLabel: string;
  changeLabel: string;
  decision: ScopeItemDecision;
  timestamp: string;
}

export interface ApprovalRecord {
  id: string;
  version: string;
  status: ApprovalStatus;
  actedAt: string;
  reviewerName: string;
  note: string;
  readinessScore: number;
  briefSnapshot: BriefField[];
}

export interface ScopeChangeHistoryEntry {
  id: string;
  checkedAt: string;
  message: string;
  baselineVersion: string;
  replyMode?: ScopeReplyMode;
  response: ScopeCheckResponse;
  itemDecisions?: Record<string, ScopeChangeApprovalRecord>;
  decisionLog?: ScopeDecisionLogEntry[];
}

export interface ProjectWorkspace {
  id: string;
  name: string;
  clientName: string;
  yourName: string;
  archived: boolean;
  createdAt: string;
  updatedAt: string;
  requestText: string;
  replies: string[];
  analysis: AnalyzeResponse | null;
  editableBrief: BriefField[];
  editableChecklist: ChecklistItem[];
  checkedChecklistMap: Record<string, boolean>;
  editableQuestions: QuestionItem[];
  approvalStatus: ApprovalStatus;
  approvalHistory: ApprovalRecord[];
  requirementApprovals?: Record<string, RequirementApprovalStatus>;
  versions: BriefVersionEntry[];
  scopeChanges: ScopeChangeHistoryEntry[];
}

export interface ApprovedBriefLock {
  version: string;
  lockedAt: string;
  brief: BriefField[];
}

export interface BriefVersionEntry {
  id: string;
  label: string;
  timestamp: string;
  score: number;
  brief: BriefField[];
}

export interface VersionDiffRow {
  field: string;
  label: string;
  beforeValue: string;
  beforeStatus: "confirmed" | "to_be_confirmed" | "none";
  afterValue: string;
  afterStatus: "confirmed" | "to_be_confirmed" | "none";
  changed: boolean;
}
