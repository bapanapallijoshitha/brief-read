import { useState } from "react";
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, FileCheck2, Info, Lock, RotateCcw, ShieldAlert, XCircle } from "lucide-react";
import type {
  ApprovalRecord,
  ApprovalStatus,
  BriefField,
  ItemStatus,
  QualityCategoryScore,
  RequirementApprovalStatus,
  RiskReport,
  ScopeChangeHistoryEntry,
  ScopeCheckResponse,
  ScopeItemDecision,
  ScopeReplyMode,
  TraceabilityEntry,
} from "../types";
import { buildApprovalRequestMessage, isActionableScopeChange } from "../api";
import { CopyButton } from "./CopyButton";
import { Badge, Button, Chip, StatusBadge } from "./ui";

export function TraceabilityPanel({
  entries,
  onJumpToHighlight,
}: {
  entries: TraceabilityEntry[];
  onJumpToHighlight: (itemId: string) => void;
}) {
  const [filter, setFilter] = useState<"all" | ItemStatus>("all");
  const [selectedRowId, setSelectedRowId] = useState<string | null>(null);
  const visible = entries.filter((e) => (filter === "all" ? true : e.classification === filter));

  const totalCount = entries.length;
  const confirmedCount = entries.filter((e) => e.classification === "confirmed").length;
  const assumptionCount = entries.filter((e) => e.classification === "assumption").length;
  const unclearCount = entries.filter((e) => e.classification === "unclear").length;
  const missingCount = entries.filter((e) => e.classification === "missing").length;
  const withoutEvidenceCount = entries.filter((e) => !e.supporting_evidence).length;
  const linkedDeliverableCount = entries.filter((e) => Boolean(e.related_deliverable)).length;
  const duplicateCount = entries.filter((e) => Boolean(e.is_duplicate)).length;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "10px" }}>
        <div>
          <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>Requirement Traceability Dashboard</h3>
          <p style={{ margin: "2px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
            Every requirement has a unique ID and traces to its deliverable, acceptance criteria, and original client statement.
          </p>
        </div>
        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
          {(["all", "confirmed", "assumption", "unclear", "missing"] as const).map((k) => (
            <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>
              {k === "all" ? `All (${totalCount})` : `${k} (${entries.filter((e) => e.classification === k).length})`}
            </Chip>
          ))}
        </div>
      </div>

      {/* Traceability Summary Metrics */}
      <div
        aria-label="Traceability dashboard summary"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))",
          gap: "8px",
          marginBottom: "12px",
        }}
      >
        {[
          { label: "Total requirements", value: totalCount },
          { label: "Confirmed requirements", value: confirmedCount },
          { label: "Assumptions", value: assumptionCount },
          { label: "Unclear requirements", value: unclearCount },
          { label: "Missing requirements", value: missingCount },
          { label: "Without evidence", value: withoutEvidenceCount },
          { label: "Linked to deliverables", value: linkedDeliverableCount },
        ].map((stat) => (
          <div
            key={stat.label}
            style={{
              padding: "8px 10px",
              borderRadius: "var(--r-sm)",
              border: "1px solid var(--border-subtle)",
              background: "var(--surface-page)",
            }}
          >
            <div style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>{stat.label}</div>
            <strong style={{ fontSize: "var(--fs-18)" }}>{stat.value}</strong>
          </div>
        ))}
      </div>
      {duplicateCount > 0 && (
        <p style={{ margin: "0 0 8px", fontSize: "var(--fs-12)", color: "var(--needs-check-text)" }}>
          {duplicateCount} overlapping or duplicate requirement mention{duplicateCount === 1 ? "" : "s"} flagged for consolidation.
        </p>
      )}

      <div className="diff-table-wrap">
        <table className="diff-table" aria-label="Requirement traceability matrix">
          <thead>
            <tr>
              <th scope="col">ID &amp; Requirement</th>
              <th scope="col">Status</th>
              <th scope="col">Original Statement &amp; Evidence</th>
              <th scope="col">Deliverable &amp; Criteria</th>
              <th scope="col">Final Brief Decision</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const isExpanded = selectedRowId === row.id;
              return (
                <tr key={row.id}>
                  <td>
                    <div style={{ display: "flex", gap: "4px", flexWrap: "wrap", alignItems: "center", marginBottom: "2px" }}>
                      <Badge tone="brand">{row.req_code || row.id}</Badge>
                      {row.priority_level && <Badge>{row.priority_level}</Badge>}
                      {row.is_duplicate && (
                        <Badge tone="changed">Duplicate of {row.duplicate_of || "earlier"}</Badge>
                      )}
                    </div>
                    <strong>{row.field_label}</strong>
                    <div style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                      {row.extracted_requirement}
                    </div>
                  </td>
                  <td>
                    <StatusBadge status={row.classification} />
                    <div style={{ marginTop: "4px", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                      {row.verification_status.replace(/_/g, " ")}
                    </div>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="review-quote-btn"
                      style={{ fontSize: "var(--fs-12)", textAlign: "left" }}
                      onClick={() => {
                        setSelectedRowId(isExpanded ? null : row.id);
                        if (row.supporting_evidence) onJumpToHighlight(row.item_id);
                      }}
                    >
                      {row.supporting_evidence ? `“${row.supporting_evidence}”` : "View original statement"}
                    </button>
                    {(isExpanded || Boolean(row.original_sentence)) && (
                      <div style={{ marginTop: "4px", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                        {row.original_sentence}
                      </div>
                    )}
                  </td>
                  <td style={{ fontSize: "var(--fs-12)" }}>
                    <div><strong>{row.related_deliverable || "Project deliverable"}</strong></div>
                    <div style={{ marginTop: "3px", color: "var(--text-muted)" }}>
                      Acceptance: {row.acceptance_criteria || "To be confirmed"}
                    </div>
                  </td>
                  <td style={{ fontSize: "var(--fs-12)" }}>
                    <div><strong>{row.final_decision}</strong></div>
                    <div style={{ color: "var(--text-muted)" }}>{row.rationale}</div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function RiskAssessmentPanel({
  riskReport,
  qualityCategories,
  suggestions,
  onJumpToQuestion,
  readinessScore,
  readinessLabel,
}: {
  riskReport: RiskReport;
  qualityCategories: QualityCategoryScore[];
  suggestions: string[];
  onJumpToQuestion: (qId: string) => void;
  readinessScore?: number;
  readinessLabel?: string;
}) {
  const [sevFilter, setSevFilter] = useState<"all" | "critical" | "high" | "medium" | "low">("all");
  const [showMedium, setShowMedium] = useState(false);
  const [showLow, setShowLow] = useState(false);

  const items = riskReport.items.filter((r) => (sevFilter === "all" ? true : r.severity === sevFilter));
  const highAndCrit = items.filter((r) => r.severity === "critical" || r.severity === "high");
  const mediumRisks = items.filter((r) => r.severity === "medium");
  const lowRisks = items.filter((r) => r.severity === "low");

  const revPolicyLabel =
    riskReport.revision_policy === "explicit_cap"
      ? "Revision policy: Explicit cap"
      : riskReport.revision_policy === "unlimited"
        ? "Revision policy: Unlimited (scope risk)"
        : riskReport.revision_policy === "ambiguous"
          ? "Revision policy: Ambiguous wording"
          : "Revision policy: Not mentioned";

  const renderRiskCard = (rk: (typeof riskReport.items)[number]) => {
    const isCriticalOrHigh = rk.severity === "critical" || rk.severity === "high";
    const isMedium = rk.severity === "medium";
    const cardClass = isCriticalOrHigh
      ? "review-card review-card-missing"
      : isMedium
        ? "review-card review-card-unclear"
        : "review-card";
    const pillClass = isCriticalOrHigh
      ? "severity-pill severity-serious"
      : isMedium
        ? "severity-pill severity-warning"
        : "severity-pill severity-info";

    return (
      <article key={rk.id} className={cardClass}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
            <span className={pillClass}>
              {isCriticalOrHigh || isMedium ? (
                <AlertTriangle size={12} aria-hidden="true" />
              ) : (
                <Info size={12} aria-hidden="true" />
              )}
              <span>{rk.severity} risk</span>
            </span>
            <Badge>{rk.field_label}</Badge>
            <Badge tone={rk.resolved ? "brand" : "neutral"}>
              {rk.resolved ? "Resolved" : "Open"}
            </Badge>
          </div>
          {rk.related_question_id && (
            <Button variant="ghost" size="sm" onClick={() => onJumpToQuestion(rk.related_question_id!)}>
              Go to question
            </Button>
          )}
        </div>

        <h4 style={{ margin: "6px 0 4px", fontSize: "var(--fs-14)" }}>{rk.title}</h4>
        <dl className="risk-dl">
          <dt>Supporting quote(s):</dt>
          <dd>{rk.evidence || (rk.quote ? `“${rk.quote}”` : "Not stated in client request")}</dd>
          <dt>Why it matters:</dt>
          <dd>{rk.why_important}</dd>
          <dt>Recommended action:</dt>
          <dd><strong>{rk.recommended_action}</strong></dd>
          {rk.suggested_question && (
            <>
              <dt>Ready-to-send question:</dt>
              <dd style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                <span>{rk.suggested_question}</span>
                <CopyButton
                  size="sm"
                  variant="ghost"
                  label="Copy question"
                  getText={() => rk.suggested_question || ""}
                />
              </dd>
            </>
          )}
        </dl>
      </article>
    );
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
      {/* Executive Project Readiness & Risk Header */}
      <div className="readiness-card" style={{ marginTop: 0 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <ShieldAlert size={18} aria-hidden="true" />
            <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>
              Project Readiness &amp; Risk Report
              {typeof readinessScore === "number" ? ` (${readinessScore}/100)` : ""}
            </h3>
          </div>
          <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", alignItems: "center" }}>
            <Badge tone={riskReport.revision_policy === "unlimited" ? "changed" : "neutral"}>
              {revPolicyLabel}
            </Badge>
            <span
              className={`severity-pill severity-${
                riskReport.overall_risk === "critical" || riskReport.overall_risk === "high"
                  ? "serious"
                  : riskReport.overall_risk === "medium"
                    ? "warning"
                    : "info"
              }`}
            >
              Overall risk: {riskReport.overall_risk.toUpperCase()}
            </span>
          </div>
        </div>
        <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
          Decision-support indicator, not a guarantee that a project is safe to accept.
          {readinessLabel ? ` Status: ${readinessLabel}.` : ""}
        </p>
        <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>
          {riskReport.summary}
        </p>

        {/* Evidence-Based Brief Quality Rubric */}
        {qualityCategories.length > 0 && (
          <div style={{ marginTop: "12px", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "8px" }}>
            {qualityCategories.map((qc) => (
              <div
                key={qc.category}
                style={{
                  padding: "8px 10px",
                  borderRadius: "var(--r-sm)",
                  border: "1px solid var(--border-subtle)",
                  background: "var(--surface-card)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: "6px", fontSize: "var(--fs-12)", fontWeight: 700 }}>
                  <span>{qc.label}</span>
                  <span>
                    {qc.earned} / {qc.weight}
                  </span>
                </div>
                <div className="readiness-bar-track" style={{ marginTop: "5px", height: "6px" }}>
                  <div
                    className="readiness-bar-fill"
                    style={{ width: `${Math.min(100, Math.round((qc.earned / qc.weight) * 100))}%` }}
                  />
                </div>
                <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                  {qc.explanation}
                </p>
              </div>
            ))}
          </div>
        )}

        {suggestions.length > 0 && (
          <div style={{ marginTop: "10px", fontSize: "var(--fs-12)" }}>
            <strong>Improvement suggestions:</strong>
            <ul style={{ margin: "4px 0 0", paddingLeft: "18px", color: "var(--text-secondary)" }}>
              {suggestions.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Severity Filter Chips */}
      <div className="filter-row" style={{ marginBottom: 0 }}>
        {(
          [
            ["all", `All risks (${riskReport.items.length})`],
            ["critical", `Critical (${riskReport.critical_count})`],
            ["high", `High (${riskReport.high_count})`],
            ["medium", `Medium (${riskReport.medium_count})`],
            ["low", `Low (${riskReport.low_count})`],
          ] as const
        ).map(([k, lbl]) => (
          <Chip
            key={k}
            active={sevFilter === k}
            onClick={() => {
              setSevFilter(k);
              if (k === "medium") setShowMedium(true);
              if (k === "low") setShowLow(true);
            }}
          >
            {lbl}
          </Chip>
        ))}
      </div>

      {/* High & Critical Risks (Always visible) */}
      {highAndCrit.length > 0 && (
        <div className="review-list" aria-label="High and critical risks">
          {highAndCrit.map(renderRiskCard)}
        </div>
      )}

      {/* Medium Risks (Collapsed by default with keyboard-accessible toggle) */}
      {mediumRisks.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <button
            type="button"
            className="risk-collapse-btn"
            aria-expanded={showMedium || sevFilter === "medium"}
            onClick={() => setShowMedium((v) => !v)}
          >
            <span>
              Medium ({mediumRisks.length}) — {showMedium || sevFilter === "medium" ? "hide" : "show"}
            </span>
            {showMedium || sevFilter === "medium" ? (
              <ChevronDown size={15} aria-hidden="true" />
            ) : (
              <ChevronRight size={15} aria-hidden="true" />
            )}
          </button>
          {(showMedium || sevFilter === "medium") && (
            <div className="review-list" aria-label="Medium priority risks">
              {mediumRisks.map(renderRiskCard)}
            </div>
          )}
        </div>
      )}

      {/* Low Risks (Collapsed by default, non-critical styling) */}
      {lowRisks.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <button
            type="button"
            className="risk-collapse-btn"
            aria-expanded={showLow || sevFilter === "low"}
            onClick={() => setShowLow((v) => !v)}
          >
            <span>
              Low ({lowRisks.length}) — {showLow || sevFilter === "low" ? "hide" : "show"}
            </span>
            {showLow || sevFilter === "low" ? (
              <ChevronDown size={15} aria-hidden="true" />
            ) : (
              <ChevronRight size={15} aria-hidden="true" />
            )}
          </button>
          {(showLow || sevFilter === "low") && (
            <div className="review-list" aria-label="Low priority risks">
              {lowRisks.map(renderRiskCard)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const REQ_STATUS_META: Record<RequirementApprovalStatus, { label: string; pillClass: string }> = {
  pending: { label: "Pending", pillClass: "severity-warning" },
  approved: { label: "Approved", pillClass: "severity-info" },
  rejected: { label: "Rejected", pillClass: "severity-serious" },
  needs_clarification: { label: "Needs Clarification", pillClass: "severity-warning" },
};

export function ClientApprovalPanel({
  approvalStatus,
  approvalHistory,
  traceabilityEntries = [],
  requirementApprovals = {},
  currentBrief,
  readinessScore,
  onRecordDecision,
  onUpdateRequirementApproval,
}: {
  approvalStatus: ApprovalStatus;
  approvalHistory: ApprovalRecord[];
  traceabilityEntries?: TraceabilityEntry[];
  requirementApprovals?: Record<string, RequirementApprovalStatus>;
  currentBrief: BriefField[];
  readinessScore: number;
  onRecordDecision: (status: ApprovalStatus, reviewerName: string, note: string) => void;
  onUpdateRequirementApproval?: (reqId: string, status: RequirementApprovalStatus) => void;
}) {
  const [reviewerName, setReviewerName] = useState("");
  const [decisionNote, setDecisionNote] = useState("");
  const [inspectingId, setInspectingId] = useState<string | null>(null);

  const inspected = approvalHistory.find((a) => a.id === inspectingId) || null;
  const approvedRecords = approvalHistory.filter((a) => a.status === "approved");
  const latestApproved = approvedRecords[approvedRecords.length - 1] || null;
  const activeReqs = traceabilityEntries.filter((e) => e.classification !== "missing");

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
      <div className="readiness-card" style={{ marginTop: 0 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <FileCheck2 size={18} aria-hidden="true" />
            <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>Client Approval &amp; Baseline Sign-off</h3>
          </div>
          <span
            className={`severity-pill ${
              approvalStatus === "approved"
                ? "severity-info"
                : approvalStatus === "rejected"
                  ? "severity-serious"
                  : "severity-warning"
            }`}
          >
            Status: {approvalStatus.replace(/_/g, " ").toUpperCase()}
          </span>
        </div>

        <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>
          {latestApproved
            ? `Active scope baseline: ${latestApproved.version} approved on ${new Date(latestApproved.actedAt).toLocaleString()}${latestApproved.reviewerName ? ` by ${latestApproved.reviewerName}` : ""}.`
            : "No client approval has been recorded yet. Record an actual approval action before locking the baseline for scope-change checks."}
        </p>
      </div>

      {/* Per-Requirement Client Approval Workflow (Separate from AI extraction) */}
      {onUpdateRequirementApproval && (
        <div className="brief-section-block">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "8px" }}>
            <div>
              <h4 style={{ margin: 0, fontSize: "var(--fs-14)" }}>
                Requirement-by-Requirement Client Review ({activeReqs.length})
              </h4>
              <p style={{ margin: "2px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                Explicit human sign-off decisions kept strictly separate from automated extraction suggestions.
              </p>
            </div>
          </div>
          {activeReqs.length === 0 ? (
            <p style={{ margin: 0, fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
              Analyze a client request first to review individual requirements.
            </p>
          ) : (
            <div className="diff-table-wrap">
              <table className="diff-table" aria-label="Requirement approval review table">
                <thead>
                  <tr>
                    <th scope="col">ID &amp; Requirement</th>
                    <th scope="col">Client Evidence</th>
                    <th scope="col">Human Approval Status</th>
                    <th scope="col">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {activeReqs.map((req) => {
                    const st: RequirementApprovalStatus = requirementApprovals[req.id] || "pending";
                    const meta = REQ_STATUS_META[st];
                    return (
                      <tr key={req.id}>
                        <td>
                          <strong>{req.req_code || req.id}</strong> · {req.field_label}
                          <div style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                            {req.extracted_requirement}
                          </div>
                        </td>
                        <td style={{ fontSize: "var(--fs-12)" }}>
                          {req.supporting_evidence ? `“${req.supporting_evidence}”` : "To be confirmed"}
                        </td>
                        <td>
                          <span className={`severity-pill ${meta.pillClass}`}>{meta.label}</span>
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: "4px", flexWrap: "wrap" }}>
                            {(
                              [
                                ["approved", "Approve"],
                                ["needs_clarification", "Clarify"],
                                ["rejected", "Reject"],
                                ["pending", "Pending"],
                              ] as const
                            ).map(([nextSt, btnLabel]) => (
                              <Button
                                key={nextSt}
                                variant={st === nextSt ? "primary" : "ghost"}
                                size="sm"
                                onClick={() => onUpdateRequirementApproval(req.id, nextSt)}
                              >
                                {btnLabel}
                              </Button>
                            ))}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Record Approval Action Form */}
      <div className="brief-section-block">
        <h4 style={{ margin: "0 0 8px", fontSize: "var(--fs-14)" }}>Record Client Sign-Off Action</h4>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", marginBottom: "8px" }}>
          <label style={{ display: "flex", flexDirection: "column", gap: "4px", flex: "1 1 180px", fontSize: "var(--fs-12)", fontWeight: 600 }}>
            <span>Client / Reviewer name</span>
            <input
              type="text"
              className="ui-input"
              placeholder="e.g. Client Name"
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
            />
          </label>
          <label style={{ display: "flex", flexDirection: "column", gap: "4px", flex: "2 1 260px", fontSize: "var(--fs-12)", fontWeight: 600 }}>
            <span>Approval note / requested changes</span>
            <input
              type="text"
              className="ui-input"
              placeholder="Optional approval comment or required change details..."
              value={decisionNote}
              onChange={(e) => setDecisionNote(e.target.value)}
            />
          </label>
        </div>

        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <Button
            variant="primary"
            size="sm"
            disabled={currentBrief.length === 0}
            onClick={() => {
              onRecordDecision("approved", reviewerName.trim(), decisionNote.trim());
              setDecisionNote("");
            }}
          >
            <CheckCircle2 size={14} aria-hidden="true" />
            <span>Approve brief (Lock baseline)</span>
          </Button>
          <Button
            variant="secondary"
            size="sm"
            disabled={currentBrief.length === 0}
            onClick={() => {
              onRecordDecision("changes_requested", reviewerName.trim(), decisionNote.trim());
              setDecisionNote("");
            }}
          >
            <RotateCcw size={14} aria-hidden="true" />
            <span>Request changes</span>
          </Button>
          <Button
            variant="danger"
            size="sm"
            disabled={currentBrief.length === 0}
            onClick={() => {
              onRecordDecision("rejected", reviewerName.trim(), decisionNote.trim());
              setDecisionNote("");
            }}
          >
            <XCircle size={14} aria-hidden="true" />
            <span>Reject brief</span>
          </Button>
        </div>
        <p style={{ margin: "6px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
          Current readiness at decision time: {readinessScore}/100. Every approval stamps a sequential version (`v1`, `v2`, ...) with exact date &amp; time.
        </p>
      </div>

      {/* Approval Audit Log & Version Inspector */}
      <div className="brief-section-block">
        <h4 style={{ margin: "0 0 8px", fontSize: "var(--fs-14)" }}>
          Approval History ({approvalHistory.length})
        </h4>
        {approvalHistory.length === 0 ? (
          <p style={{ margin: 0, fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
            No sign-off actions recorded yet.
          </p>
        ) : (
          <div className="diff-table-wrap">
            <table className="diff-table" aria-label="Client approval history">
              <thead>
                <tr>
                  <th scope="col">Version</th>
                  <th scope="col">Status</th>
                  <th scope="col">Date &amp; Time</th>
                  <th scope="col">By / Notes</th>
                  <th scope="col">Inspect</th>
                </tr>
              </thead>
              <tbody>
                {[...approvalHistory].reverse().map((rec) => (
                  <tr key={rec.id}>
                    <td><strong>{rec.version}</strong></td>
                    <td>{rec.status.replace(/_/g, " ")}</td>
                    <td>{new Date(rec.actedAt).toLocaleString()}</td>
                    <td>
                      {rec.reviewerName || "Client"}
                      {rec.note ? ` — ${rec.note}` : ""}
                    </td>
                    <td>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setInspectingId(inspectingId === rec.id ? null : rec.id)}
                      >
                        {inspectingId === rec.id ? "Hide" : "View baseline"}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {inspected && (
          <div style={{ marginTop: "10px", padding: "10px", border: "1px dashed var(--border-strong)", borderRadius: "var(--r-sm)" }}>
            <strong>Snapshot: {inspected.version} ({inspected.status}) — {new Date(inspected.actedAt).toLocaleString()}</strong>
            <ul style={{ margin: "6px 0 0", paddingLeft: "18px", fontSize: "var(--fs-12)" }}>
              {inspected.briefSnapshot.map((bf) => (
                <li key={bf.field}>
                  <strong>{bf.label}:</strong> {bf.value.trim() || (bf.unclear_hint ? `To be confirmed — ${bf.unclear_hint}` : "To be confirmed")}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

export function ScopeChangeManagementPanel({
  hasApprovedBaseline,
  baselineVersion,
  laterMessageText,
  onChangeLaterMessage,
  replyMode,
  onChangeReplyMode,
  scopeCheckLoading,
  scopeCheckError,
  latestResult,
  scopeHistory,
  onRunScopeCheck,
  onUpdateItemDecision,
}: {
  hasApprovedBaseline: boolean;
  baselineVersion: string;
  laterMessageText: string;
  onChangeLaterMessage: (v: string) => void;
  replyMode: ScopeReplyMode;
  onChangeReplyMode: (mode: ScopeReplyMode) => void;
  scopeCheckLoading: boolean;
  scopeCheckError: string | null;
  latestResult: ScopeCheckResponse | null;
  scopeHistory: ScopeChangeHistoryEntry[];
  onRunScopeCheck: () => void;
  onUpdateItemDecision: (historyEntryId: string, itemId: string, decision: ScopeItemDecision) => void;
}) {
  const activeEntry = scopeHistory.find((h) => h.response === latestResult) ?? scopeHistory[0];
  const pendingCount = scopeHistory.reduce((acc, entry) => {
    const actionable = (entry.response.items || []).filter(isActionableScopeChange);
    return (
      acc +
      actionable.filter((it) => (entry.itemDecisions?.[it.id]?.decision ?? "pending") === "pending").length
    );
  }, 0);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
      <div className="readiness-card" style={{ marginTop: 0 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <Lock size={16} aria-hidden="true" />
            <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>Scope Change Management</h3>
          </div>
          <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
            {pendingCount > 0 && (
              <Badge tone="changed">{pendingCount} Pending decision{pendingCount === 1 ? "" : "s"}</Badge>
            )}
            <Badge tone={hasApprovedBaseline ? "brand" : "changed"}>
              {hasApprovedBaseline ? `Approved Baseline: ${baselineVersion}` : "Comparing vs unapproved draft"}
            </Badge>
          </div>
        </div>
        {!hasApprovedBaseline && (
          <p style={{ margin: "6px 0 0", fontSize: "var(--fs-12)", color: "var(--needs-check-text)" }}>
            Tip: Record a client approval in the <strong>Approval</strong> tab first to lock an official signed baseline.
          </p>
        )}
      </div>

      <section className="scope-check-panel" style={{ marginTop: 0 }} aria-label="Check a later message">
        <label htmlFor="scope-later-msg" style={{ fontSize: "var(--fs-14)", fontWeight: 700 }}>
          Check a follow-up client message against {baselineVersion}
        </label>

        <fieldset style={{ border: "none", padding: 0, margin: "8px 0 0" }}>
          <legend style={{ fontSize: "var(--fs-12)", fontWeight: 700, color: "var(--text-secondary)", marginBottom: "4px" }}>
            How does this client reply relate to the baseline?
          </legend>
          <div className="reply-mode-group">
            <label className={`reply-mode-option ${replyMode === "incremental" ? "is-selected" : ""}`}>
              <span style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 700, fontSize: "var(--fs-14)" }}>
                <input
                  type="radio"
                  name="scope-reply-mode"
                  value="incremental"
                  checked={replyMode === "incremental"}
                  onChange={() => onChangeReplyMode("incremental")}
                />
                <span>Adds to the original</span>
              </span>
              <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)", paddingLeft: "20px" }}>
                Incremental reply: unmentioned baseline items stay Unchanged unless explicitly removed.
              </span>
            </label>
            <label className={`reply-mode-option ${replyMode === "replace" ? "is-selected" : ""}`}>
              <span style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 700, fontSize: "var(--fs-14)" }}>
                <input
                  type="radio"
                  name="scope-reply-mode"
                  value="replace"
                  checked={replyMode === "replace"}
                  onChange={() => onChangeReplyMode("replace")}
                />
                <span>Replaces the full scope</span>
              </span>
              <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)", paddingLeft: "20px" }}>
                Full replacement: baseline items missing from this reply are flagged Removed for your review.
              </span>
            </label>
          </div>
        </fieldset>

        <textarea
          id="scope-later-msg"
          rows={3}
          aria-label="Later client message for scope check"
          className="ui-textarea"
          style={{ marginTop: "8px" }}
          placeholder="Paste a later client request or change note (e.g. 'Also add a FAQ page and move deadline to 10 days')..."
          value={laterMessageText}
          onChange={(e) => onChangeLaterMessage(e.target.value)}
        />
        <div style={{ display: "flex", gap: "8px", marginTop: "8px", flexWrap: "wrap" }}>
          <Button variant="primary" size="sm" loading={scopeCheckLoading} onClick={onRunScopeCheck}>
            Check scope impact
          </Button>
          {latestResult && (
            <CopyButton
              variant="secondary"
              size="sm"
              label="Copy template reply"
              getText={() => latestResult.suggested_reply}
            />
          )}
        </div>
        {scopeCheckError && (
          <p style={{ color: "var(--missing-text)", fontSize: "var(--fs-12)", marginTop: "6px" }}>{scopeCheckError}</p>
        )}

        {latestResult && (
          <div style={{ marginTop: "12px" }}>
            {latestResult.scope_expansion_detected && (
              <div className="notice-banner notice-warning" role="status" style={{ marginBottom: "10px" }}>
                <strong>Scope change detected:</strong> Review pending items below. Approved changes update the Brief; Pending and Rejected stay in history only.
              </div>
            )}
            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "8px" }}>
              <Badge tone="brand">Added: {latestResult.new_item_count}</Badge>
              <Badge tone="changed">Modified: {latestResult.changes_existing_count}</Badge>
              <Badge tone="changed">Removed: {latestResult.removed_count ?? 0}</Badge>
              <Badge>Unchanged: {latestResult.in_scope_count}</Badge>
              <Badge>Unclear: {latestResult.unclear_count}</Badge>
              <Badge>
                Mode: {latestResult.reply_mode === "replace" ? "Replaces the full scope" : "Adds to the original"}
              </Badge>
            </div>
            {latestResult.overall_impact_summary && (
              <p style={{ margin: "0 0 8px", fontSize: "var(--fs-14)", fontWeight: 700 }}>
                {latestResult.overall_impact_summary}
              </p>
            )}
            {latestResult.items.length === 0 ? (
              <p style={{ fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>{latestResult.suggested_reply}</p>
            ) : (
              <div className="diff-table-wrap">
                <table className="diff-table" aria-label="Scope change impact analysis">
                  <thead>
                    <tr>
                      <th scope="col">Label &amp; ID</th>
                      <th scope="col">Change &amp; Supporting Quote</th>
                      <th scope="col">Impact Notes (estimate)</th>
                      <th scope="col">Decision &amp; Request</th>
                    </tr>
                  </thead>
                  <tbody>
                    {latestResult.items.map((sc) => {
                      const label =
                        sc.change_label ||
                        (sc.change_category === "new_requirement"
                          ? "Added"
                          : sc.change_category === "modified_requirement"
                            ? "Modified"
                            : sc.change_category === "removed_requirement"
                              ? "Removed"
                              : sc.change_category === "unclear_change"
                                ? "Unclear change"
                                : "Unchanged");
                      const actionable = isActionableScopeChange(sc);
                      const curDecision: ScopeItemDecision = activeEntry?.itemDecisions?.[sc.id]?.decision ?? "pending";
                      return (
                        <tr key={sc.id} className={actionable ? "diff-row-changed" : ""}>
                          <td>
                            <div style={{ display: "flex", gap: "4px", flexWrap: "wrap", alignItems: "center" }}>
                              <Badge tone={actionable ? "brand" : "neutral"}>{label}</Badge>
                              {sc.requirement_id && <Badge>{sc.requirement_id}</Badge>}
                              {sc.needs_review && label === "Removed" && (
                                <Badge tone="changed">needs your review</Badge>
                              )}
                            </div>
                            <div style={{ marginTop: "4px" }}>
                              <strong>{sc.field_label}</strong>
                            </div>
                          </td>
                          <td>
                            {sc.quote_verified !== false ? (
                              <div>
                                Quote: <code>“{sc.quote}”</code>
                              </div>
                            ) : (
                              <div style={{ fontSize: "var(--fs-12)", color: "var(--needs-check-text)" }}>
                                Baseline item omitted from replacement message: <strong>“{sc.previous_requirement || sc.quote}”</strong>
                              </div>
                            )}
                            {label === "Modified" && sc.previous_requirement && (
                              <div style={{ marginTop: "4px", display: "flex", gap: "6px", flexWrap: "wrap", alignItems: "center" }}>
                                <del className="diff-del">{sc.previous_requirement}</del>
                                <span aria-hidden="true">→</span>
                                <mark className="diff-add">{sc.updated_requirement || sc.quote}</mark>
                              </div>
                            )}
                            {label === "Removed" && sc.previous_requirement && (
                              <div style={{ marginTop: "4px" }}>
                                <del className="diff-del">{sc.previous_requirement}</del>
                              </div>
                            )}
                            <div style={{ marginTop: "3px", fontSize: "var(--fs-12)" }}>
                              {sc.exact_change || sc.suggested_response}
                            </div>
                            {sc.change_reason && (
                              <div style={{ marginTop: "2px", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                                Reason: {sc.change_reason}
                              </div>
                            )}
                          </td>
                          <td>
                            <div>{sc.deliverable_impact || sc.suggested_response}</div>
                            {sc.suggested_cost_impact && (
                              <div style={{ marginTop: "3px", fontSize: "var(--fs-12)" }}>{sc.suggested_cost_impact}</div>
                            )}
                            {sc.suggested_timeline_impact && (
                              <div style={{ marginTop: "2px", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                                {sc.suggested_timeline_impact}
                              </div>
                            )}
                          </td>
                          <td>
                            {!actionable ? (
                              <span className="severity-pill severity-info">In scope (Unchanged)</span>
                            ) : (
                              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                                <div style={{ display: "flex", gap: "4px", flexWrap: "wrap" }} role="group" aria-label={`Decision for ${sc.field_label}`}>
                                  {(["pending", "approved", "rejected"] as const).map((dec) => (
                                    <Button
                                      key={dec}
                                      size="sm"
                                      variant={curDecision === dec ? "primary" : "secondary"}
                                      aria-pressed={curDecision === dec}
                                      onClick={() => activeEntry && onUpdateItemDecision(activeEntry.id, sc.id, dec)}
                                    >
                                      {dec === "pending" ? "Pending" : dec === "approved" ? "Approved" : "Rejected"}
                                    </Button>
                                  ))}
                                </div>
                                {curDecision === "pending" && (
                                  <CopyButton
                                    size="sm"
                                    variant="ghost"
                                    label="Copy approval request"
                                    getText={() => buildApprovalRequestMessage(sc)}
                                  />
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {latestResult.clarification_questions && latestResult.clarification_questions.length > 0 && (
              <div style={{ marginTop: "10px", padding: "10px", border: "1px solid var(--border-subtle)", borderRadius: "var(--r-sm)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                  <strong style={{ fontSize: "var(--fs-14)" }}>Clarification questions before approving changes</strong>
                  <CopyButton
                    size="sm"
                    variant="secondary"
                    label="Copy questions"
                    getText={() => latestResult.clarification_questions!.map((q, idx) => `${idx + 1}. ${q}`).join("\n")}
                  />
                </div>
                <ol style={{ margin: "6px 0 0", paddingLeft: "18px", fontSize: "var(--fs-12)" }}>
                  {latestResult.clarification_questions.map((q, idx) => (
                    <li key={idx}>{q}</li>
                  ))}
                </ol>
              </div>
            )}
          </div>
        )}
      </section>

      {scopeHistory.length > 0 && (
        <div className="brief-section-block">
          <h4 style={{ margin: "0 0 8px", fontSize: "var(--fs-14)" }}>
            Complete Change History ({scopeHistory.length})
          </h4>
          <ul style={{ margin: 0, paddingLeft: "18px", fontSize: "var(--fs-12)", display: "flex", flexDirection: "column", gap: "8px" }}>
            {scopeHistory.map((entry) => {
              const modeTxt = entry.replyMode === "replace" ? "Replaces the full scope" : "Adds to the original";
              return (
                <li key={entry.id}>
                  <div>
                    <strong>{new Date(entry.checkedAt).toLocaleString()}</strong> · {modeTxt} · {entry.baselineVersion}:{" "}
                    {entry.response.overall_impact_summary || entry.response.suggested_reply}
                  </div>
                  {(entry.response.items || []).length > 0 && (
                    <ul style={{ margin: "4px 0 0", paddingLeft: "16px", display: "flex", flexDirection: "column", gap: "3px" }}>
                      {entry.response.items.map((it) => {
                        const dec = entry.itemDecisions?.[it.id]?.decision ?? (isActionableScopeChange(it) ? "pending" : "approved");
                        const decAt = entry.itemDecisions?.[it.id]?.updatedAt;
                        const lbl = it.change_label || it.classification;
                        return (
                          <li key={it.id}>
                            <strong>[{lbl}]</strong> {it.field_label}:{" "}
                            {it.previous_requirement ? (
                              <>
                                <del>{it.previous_requirement}</del> → <strong>{it.updated_requirement || "Removed"}</strong>
                              </>
                            ) : (
                              <span>{it.updated_requirement || it.quote}</span>
                            )}{" "}
                            · Status: <strong>{isActionableScopeChange(it) ? dec.toUpperCase() : "UNCHANGED"}</strong>
                            {decAt ? ` (${new Date(decAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })})` : ""}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                  {entry.decisionLog && entry.decisionLog.length > 0 && (
                    <div style={{ marginTop: "4px", color: "var(--text-muted)" }}>
                      Status updates:{" "}
                      {entry.decisionLog
                        .slice(0, 4)
                        .map((d) => `${d.fieldLabel} -> ${d.decision} (${new Date(d.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })})`)
                        .join(" · ")}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
