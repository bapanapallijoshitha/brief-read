import { useState } from "react";
import { AlertTriangle, CheckCircle2, FileCheck2, Lock, RotateCcw, ShieldAlert, XCircle } from "lucide-react";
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
  TraceabilityEntry,
} from "../types";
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
}: {
  riskReport: RiskReport;
  qualityCategories: QualityCategoryScore[];
  suggestions: string[];
  onJumpToQuestion: (qId: string) => void;
}) {
  const [sevFilter, setSevFilter] = useState<"all" | "critical" | "high" | "medium" | "low">("all");
  const items = riskReport.items.filter((r) => (sevFilter === "all" ? true : r.severity === sevFilter));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
      {/* Executive Quality & Risk Header */}
      <div className="readiness-card" style={{ marginTop: 0 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <ShieldAlert size={18} aria-hidden="true" />
            <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>Project Readiness &amp; Risk Report</h3>
          </div>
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
        <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>
          {riskReport.summary}
        </p>

        {/* 5-Parameter Evidence-Based Brief Quality Rubric */}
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
          <Chip key={k} active={sevFilter === k} onClick={() => setSevFilter(k)}>
            {lbl}
          </Chip>
        ))}
      </div>

      {/* Detailed 4-Part Risk Cards */}
      <div className="review-list">
        {items.map((rk) => (
          <article key={rk.id} className="review-card review-card-missing">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                <span
                  className={`severity-pill severity-${
                    rk.severity === "critical" || rk.severity === "high"
                      ? "serious"
                      : rk.severity === "medium"
                        ? "warning"
                        : "info"
                  }`}
                >
                  <AlertTriangle size={12} aria-hidden="true" />
                  <span>{rk.severity} risk</span>
                </span>
                <Badge>{rk.field_label}</Badge>
                {rk.impact_areas.map((a) => (
                  <Badge key={a}>{a.replace(/_/g, " ")}</Badge>
                ))}
              </div>
              {rk.related_question_id && (
                <Button variant="ghost" size="sm" onClick={() => onJumpToQuestion(rk.related_question_id!)}>
                  Go to question
                </Button>
              )}
            </div>

            <h4 style={{ margin: "6px 0 4px", fontSize: "var(--fs-14)" }}>{rk.title}</h4>
            {rk.description && (
              <p style={{ margin: "0 0 6px", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                {rk.description}
              </p>
            )}
            <dl className="risk-dl">
              <dt>Evidence:</dt>
              <dd>{rk.evidence || (rk.quote ? `“${rk.quote}”` : "Not stated in client request")}</dd>
              <dt>Missing / Unclear:</dt>
              <dd>{rk.what_is_missing_or_unclear}</dd>
              <dt>Why it matters:</dt>
              <dd>{rk.why_important}</dd>
              <dt>Possible impact:</dt>
              <dd>{rk.potential_consequence}</dd>
              <dt>Recommended action:</dt>
              <dd><strong>{rk.recommended_action}</strong></dd>
              {rk.suggested_question && (
                <>
                  <dt>Suggested question:</dt>
                  <dd>
                    <span>{rk.suggested_question}</span>
                  </dd>
                </>
              )}
            </dl>
          </article>
        ))}
      </div>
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
  scopeCheckLoading,
  scopeCheckError,
  latestResult,
  scopeHistory,
  onRunScopeCheck,
}: {
  hasApprovedBaseline: boolean;
  baselineVersion: string;
  laterMessageText: string;
  onChangeLaterMessage: (v: string) => void;
  scopeCheckLoading: boolean;
  scopeCheckError: string | null;
  latestResult: ScopeCheckResponse | null;
  scopeHistory: ScopeChangeHistoryEntry[];
  onRunScopeCheck: () => void;
}) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
      <div className="readiness-card" style={{ marginTop: 0 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <Lock size={16} aria-hidden="true" />
            <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>Scope Change Management</h3>
          </div>
          <Badge tone={hasApprovedBaseline ? "brand" : "changed"}>
            {hasApprovedBaseline ? `Approved Baseline: ${baselineVersion}` : "Comparing vs unapproved draft"}
          </Badge>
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
        <textarea
          id="scope-later-msg"
          rows={3}
          aria-label="Later client message for scope check"
          className="ui-textarea"
          style={{ marginTop: "8px" }}
          placeholder="Paste a later client request or change note (e.g. 'Also add a blog and make it 8 pages because we added new services')..."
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
                <strong>Scope expansion detected:</strong> Client added or expanded requirements beyond the agreed baseline. Approval is marked <em>Pending approval</em> until confirmed.
              </div>
            )}
            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginBottom: "8px" }}>
              <Badge tone="brand">Added: {latestResult.new_item_count}</Badge>
              <Badge tone="changed">Modified: {latestResult.changes_existing_count}</Badge>
              <Badge tone="changed">Removed: {latestResult.removed_count ?? 0}</Badge>
              <Badge>Unchanged / In scope: {latestResult.in_scope_count}</Badge>
              <Badge>Unclear: {latestResult.unclear_count}</Badge>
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
                      <th scope="col">Type &amp; Approval Status</th>
                      <th scope="col">Previous → Updated Requirement</th>
                      <th scope="col">Deliverable Impact &amp; Potential Risks</th>
                      <th scope="col">Recommended Action &amp; Estimates</th>
                    </tr>
                  </thead>
                  <tbody>
                    {latestResult.items.map((sc) => (
                      <tr key={sc.id} className={sc.classification !== "in_scope" ? "diff-row-changed" : ""}>
                        <td>
                          <Badge tone="brand">{(sc.change_category || sc.classification).replace(/_/g, " ")}</Badge>
                          <div style={{ marginTop: "4px" }}>
                            <strong>{sc.field_label}</strong>
                          </div>
                          <div style={{ marginTop: "4px" }}>
                            <span className="severity-pill severity-warning">
                              {sc.classification === "in_scope" ? "Approved baseline" : "Pending approval"}
                            </span>
                          </div>
                        </td>
                        <td>
                          <div><code>“{sc.quote}”</code></div>
                          <div style={{ marginTop: "3px" }}>{sc.exact_change || sc.suggested_response}</div>
                          {sc.change_reason && (
                            <div style={{ color: "var(--text-muted)", marginTop: "2px" }}>
                              Reason: {sc.change_reason}
                            </div>
                          )}
                        </td>
                        <td>
                          <div>{sc.deliverable_impact || sc.suggested_response}</div>
                          {sc.potential_risks && sc.potential_risks.length > 0 && (
                            <div style={{ marginTop: "3px", color: "var(--missing-text)" }}>
                              Risks: {sc.potential_risks.join(" ")}
                            </div>
                          )}
                          {sc.affected_tasks && sc.affected_tasks.length > 0 && (
                            <div style={{ marginTop: "3px", color: "var(--text-secondary)" }}>
                              Tasks: {sc.affected_tasks.join(", ")}
                            </div>
                          )}
                        </td>
                        <td>
                          {sc.recommended_action && (
                            <div style={{ fontWeight: 600 }}>{sc.recommended_action}</div>
                          )}
                          {sc.suggested_cost_impact && (
                            <div style={{ marginTop: "3px" }}>{sc.suggested_cost_impact}</div>
                          )}
                          {sc.suggested_timeline_impact && (
                            <div style={{ marginTop: "2px", color: "var(--text-muted)" }}>
                              {sc.suggested_timeline_impact}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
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
          <ul style={{ margin: 0, paddingLeft: "18px", fontSize: "var(--fs-12)", display: "flex", flexDirection: "column", gap: "6px" }}>
            {[...scopeHistory].reverse().map((entry) => (
              <li key={entry.id}>
                <strong>{new Date(entry.checkedAt).toLocaleString()}</strong> ({entry.baselineVersion}):{" "}
                {entry.response.overall_impact_summary || entry.response.suggested_reply}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
