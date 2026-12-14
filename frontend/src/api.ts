import type {
  AnalyzeResponse,
  BriefField,
  BriefVersionEntry,
  QuestionItem,
  ReadinessScore,
  ReviewItem,
  SamplePreset,
  ScopeChangeHistoryEntry,
  ScopeCheckItem,
  ScopeCheckResponse,
  ScopeReplyMode,
  TraceabilityEntry,
  VersionDiffRow,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const REQUEST_TIMEOUT_MS = 65000;

export const SAMPLE_PRESETS: SamplePreset[] = [
  {
    id: "clear-requirements",
    label: "Clear requirements",
    description: "Complete brief with deliverables, timeline, budget, content owner, and style guide.",
    request:
      "Need a 5-page React website for our dental clinic with a contact form and booking system. We will send all text and photos by 20 December. Budget is $1,500. 2 rounds of revisions included. Style guide: https://example.com. Done when deployed on our own domain.",
  },
  {
    id: "missing-budget",
    label: "Missing budget",
    description: "Clear deliverables and launch date, but no budget or price range stated.",
    request:
      "Need a 5-page business website with a contact form and booking system. We will send all text and photos by 20 December. 2 rounds of revisions included. Deploy on our domain.",
  },
  {
    id: "vague-requirements",
    label: "Vague requirements",
    description: "Short message with subjective style words, urgency, and missing scope.",
    request: "Build a modern website quickly",
    reply: "5 pages, we will send the text and photos, need it live by 20 December.",
  },
  {
    id: "contradictory-requirements",
    label: "Contradictory requirements",
    description: "Page count conflict plus self-corrected login requirement.",
    request:
      "Build a single-page React website with 5 pages, dark mode, and contact form. No login needed. Wait—user accounts are required. Need it ASAP.",
    reply: "Let's stick to 5 pages (Home, About, Services, Pricing, Contact) and include login.",
  },
  {
    id: "scope-creep-reply",
    label: "Scope-creep reply",
    description: "Approved baseline followed by a client reply requesting extra pages (Added change).",
    request:
      "Need a 5-page business website with a contact form. We will send all text and photos by 20 December. Budget is $1,500.",
    scopeReply: "Also please add a blog page and FAQ page.",
  },
  {
    id: "no-change-reply",
    label: "No-change reply",
    description: "Follow-up reply confirming the agreed scope (all Unchanged, none Removed).",
    request:
      "Need a 5-page business website with a contact form. We will send all text and photos by 20 December. Budget is $1,500.",
    scopeReply: "Sounds good — let's proceed with the 5-page website and contact form for $1,500.",
  },
];

export class ApiError extends Error {
  kind: "offline" | "timeout" | "rate_limited" | "validation" | "server" | "aborted";
  constructor(
    message: string,
    kind: "offline" | "timeout" | "rate_limited" | "validation" | "server" | "aborted"
  ) {
    super(message);
    this.kind = kind;
  }
}

async function parseApiError(res: Response, fallback: string): Promise<ApiError> {
  const text = await res.text().catch(() => "");
  let detail: string | null = null;
  if (text) {
    try {
      const parsed = JSON.parse(text);
      if (parsed?.detail) detail = String(parsed.detail);
    } catch {
      // Non-JSON error (e.g. Vite proxy error when backend is offline)
    }
  }
  if (res.status === 429) {
    return new ApiError(
      detail || "Rate limit reached (60 requests/min). Please wait a few seconds and retry.",
      "rate_limited"
    );
  }
  if (res.status === 408 || res.status === 504) {
    return new ApiError(
      "The analysis request timed out. Please retry.",
      "timeout"
    );
  }
  if (res.status === 422 || res.status === 400) {
    return new ApiError(detail || "Please check your input and try again.", "validation");
  }
  if (res.status >= 500 && !detail && !API_BASE) {
    return new ApiError(
      "Cannot reach the BriefReady backend on port 8000. Start the backend server and retry.",
      "offline"
    );
  }
  return new ApiError(detail || `${fallback} (HTTP ${res.status})`, "server");
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  externalSignal?: AbortSignal
): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;
  const timer = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      window.clearTimeout(timer);
      throw new ApiError("Request superseded by newer input.", "aborted");
    }
    externalSignal.addEventListener("abort", onExternalAbort, { once: true });
  }
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (externalSignal?.aborted || (!timedOut && err instanceof DOMException && err.name === "AbortError")) {
      throw new ApiError("Request superseded by newer input.", "aborted");
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(
        "The request timed out waiting for the server. Please retry.",
        "timeout"
      );
    }
    throw new ApiError(
      "Cannot reach the BriefReady backend server. Make sure it is running and retry.",
      "offline"
    );
  } finally {
    window.clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

export async function analyzeRequestApi(
  params: {
    request_text: string;
    reply_text?: string | null;
    replies?: string[];
    use_llm: boolean;
    previous_analysis?: AnalyzeResponse | null;
  },
  signal?: AbortSignal
): Promise<AnalyzeResponse> {
  const res = await fetchWithTimeout(
    `${API_BASE}/api/analyze`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    },
    signal
  );
  if (!res.ok) {
    throw await parseApiError(res, "Analysis request failed");
  }
  return res.json();
}

export async function recomputeApi(params: {
  request_text: string;
  reply_text?: string | null;
  replies?: string[];
  items: ReviewItem[];
  analysis: AnalyzeResponse;
  dismissed_conflict_ids?: string[];
  previous_analysis?: AnalyzeResponse | null;
}): Promise<AnalyzeResponse> {
  const res = await fetchWithTimeout(`${API_BASE}/api/recompute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      request_text: params.request_text,
      reply_text: params.reply_text || null,
      replies: params.replies || [],
      items: params.items,
      conflicts: params.analysis.conflicts,
      dismissed_conflict_ids: params.dismissed_conflict_ids || [],
      red_flags: params.analysis.red_flags,
      spam_report: params.analysis.spam_report || null,
      verification: params.analysis.verification,
      previous_analysis: params.previous_analysis || null,
    }),
  });
  if (!res.ok) {
    throw await parseApiError(res, "Recompute failed");
  }
  return res.json();
}

export async function scopeCheckApi(params: {
  confirmed_brief: BriefField[];
  new_message: string;
  brief_version?: string | null;
  reply_mode?: ScopeReplyMode;
  baseline_requirements?: TraceabilityEntry[];
  use_llm?: boolean;
}): Promise<ScopeCheckResponse> {
  const res = await fetchWithTimeout(`${API_BASE}/api/v1/scope-check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    throw await parseApiError(res, "Scope check failed");
  }
  return res.json();
}

export function isActionableScopeChange(item: ScopeCheckItem): boolean {
  const lbl = item.change_label || item.change_category || item.classification;
  return lbl !== "Unchanged" && lbl !== "in_scope";
}

export function buildApprovalRequestMessage(item: ScopeCheckItem): string {
  const cat = item.change_category || "new_requirement";
  if (cat === "modified_requirement") {
    return `This reply changes ${item.field_label} from "${item.previous_requirement || "previous"}" to "${item.updated_requirement || item.quote}", which may affect timeline/budget (estimate). Please confirm before I proceed.`;
  }
  if (cat === "removed_requirement") {
    return `This reply asks to remove "${item.previous_requirement || item.quote}" (${item.field_label}), which may affect deliverables/timeline (estimate). Please confirm before I remove it.`;
  }
  if (cat === "unclear_change") {
    return `Your reply mentions "${item.quote}" for ${item.field_label}, which may affect timeline/budget (estimate). Could you confirm exact specifics before I proceed?`;
  }
  return `This reply adds "${item.quote}" (${item.field_label}), which may affect timeline/budget (estimate). Please confirm before I proceed.`;
}

function isNumericPageCount(text: string): boolean {
  return /\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|single)[-\s]+(?:pages?|screens?|views?)\b/i.test(
    text.trim()
  );
}

function removePageFromScopeValue(existingVal: string, removedPhrase: string): string {
  const cleanedTarget = removedPhrase.replace(/\bpages?\b/gi, "").trim().toLowerCase();
  if (!cleanedTarget) return existingVal;
  const semiParts = existingVal.split(";").map((s) => s.trim()).filter(Boolean);
  const keptGroups: string[] = [];
  for (const grp of semiParts) {
    if (grp.toLowerCase().includes(",") || /\band\b/i.test(grp)) {
      const hasTrailingPagesWord = /\bpages?\s*$/i.test(grp);
      const body = grp.replace(/\bpages?\s*$/i, "").trim();
      const tokens = body
        .split(/\s*,\s*|\s+\band\b\s+/i)
        .map((t) => t.trim())
        .filter(Boolean)
        .filter((t) => t.toLowerCase() !== cleanedTarget && !t.toLowerCase().includes(cleanedTarget));
      if (tokens.length > 0) {
        const joined =
          tokens.length === 1
            ? tokens[0]
            : `${tokens.slice(0, -1).join(", ")} and ${tokens[tokens.length - 1]}`;
        keptGroups.push(hasTrailingPagesWord && !/\bpages?\b/i.test(joined) ? `${joined} pages` : joined);
      }
    } else if (grp.toLowerCase() !== cleanedTarget && !grp.toLowerCase().includes(cleanedTarget)) {
      keptGroups.push(grp);
    }
  }
  return keptGroups.join("; ");
}

export function applyApprovedScopeChanges(
  baseBrief: BriefField[],
  scopeHistory: ScopeChangeHistoryEntry[]
): BriefField[] {
  if (!baseBrief.length || !scopeHistory.length) return baseBrief;
  const result: BriefField[] = baseBrief.map((f) => ({ ...f, quotes: [...f.quotes] }));
  const chronological = [...scopeHistory].reverse();

  for (const entry of chronological) {
    for (const sc of entry.response.items || []) {
      if (!isActionableScopeChange(sc)) continue;
      const decision = entry.itemDecisions?.[sc.id]?.decision ?? "pending";
      if (decision !== "approved") continue;

      const idx = result.findIndex((f) => f.field === sc.field);
      const multiValue = sc.field === "features" || sc.field === "integrations" || sc.field === "project_type";
      const cat = sc.change_category || "new_requirement";

      if (cat === "removed_requirement") {
        if (idx === -1) continue;
        const target = result[idx];
        const remPhrase = (sc.previous_requirement || sc.quote || "").trim().toLowerCase();
        if (sc.field === "pages_or_scope" && !isNumericPageCount(remPhrase)) {
          const nextPagesVal = removePageFromScopeValue(target.value, remPhrase);
          if (nextPagesVal.trim()) {
            result[idx] = {
              ...target,
              value: nextPagesVal,
              status: "confirmed",
              approved_change: true,
            };
          } else {
            result[idx] = {
              ...target,
              value: "",
              status: "to_be_confirmed",
              unclear_hint: "Removed by approved scope change",
              approved_change: true,
            };
          }
          continue;
        }
        if (multiValue && target.value.trim()) {
          const parts = target.value
            .split(";")
            .map((p) => p.trim())
            .filter(Boolean)
            .filter((p) => !p.toLowerCase().includes(remPhrase) && !remPhrase.includes(p.toLowerCase()));
          if (parts.length > 0) {
            result[idx] = {
              ...target,
              value: parts.join("; "),
              status: "confirmed",
              approved_change: true,
            };
          } else {
            result[idx] = {
              ...target,
              value: "",
              status: "to_be_confirmed",
              unclear_hint: "Removed by approved scope change",
              approved_change: true,
            };
          }
        } else {
          result[idx] = {
            ...target,
            value: "",
            status: "to_be_confirmed",
            unclear_hint: "Removed by approved scope change",
            approved_change: true,
          };
        }
        continue;
      }

      const newVal = (sc.updated_requirement || sc.quote || "").trim();
      if (!newVal) continue;

      if (idx === -1) {
        result.push({
          field: sc.field,
          label: sc.field_label,
          value: newVal,
          status: "confirmed",
          quotes: sc.quote_verified === false ? [] : [newVal],
          section: "scope",
          approved_change: true,
        });
      } else {
        const cur = result[idx];
        const isPageAdd =
          sc.field === "pages_or_scope" && cat === "new_requirement" && !isNumericPageCount(newVal);
        if ((isPageAdd || (cat === "new_requirement" && multiValue)) && cur.value.trim()) {
          const existsAlready = cur.value.toLowerCase().includes(newVal.toLowerCase());
          result[idx] = {
            ...cur,
            value: existsAlready ? cur.value : `${cur.value}; ${newVal}`,
            status: "confirmed",
            quotes: sc.quote_verified === false ? cur.quotes : [...cur.quotes, newVal],
            unclear_hint: null,
            approved_change: true,
          };
        } else {
          result[idx] = {
            ...cur,
            value: newVal,
            status: "confirmed",
            quotes: sc.quote_verified === false ? cur.quotes : [newVal],
            unclear_hint: null,
            approved_change: true,
          };
        }
      }
    }
  }
  return result;
}

export function applyScopeChangesToTraceability(
  baseEntries: TraceabilityEntry[],
  scopeHistory: ScopeChangeHistoryEntry[]
): TraceabilityEntry[] {
  if (!scopeHistory.length) return baseEntries;
  const result: TraceabilityEntry[] = baseEntries.map((e) => ({ ...e }));
  const chronological = [...scopeHistory].reverse();

  for (const entry of chronological) {
    for (const sc of entry.response.items || []) {
      if (!isActionableScopeChange(sc)) continue;
      const decision = entry.itemDecisions?.[sc.id]?.decision ?? "pending";
      const cat = sc.change_category || "new_requirement";
      const quoteText = (sc.quote || sc.updated_requirement || sc.previous_requirement || "").trim();
      const targetCode = sc.requirement_id || "";

      if (cat === "removed_requirement") {
        const remName = (sc.previous_requirement || sc.quote || "").trim();
        const reasonNote = sc.change_reason ? ` Reason: ${sc.change_reason}.` : "";
        const finalDec =
          decision === "approved"
            ? `Removed (${remName}) by approved scope change.${reasonNote}`
            : decision === "rejected"
              ? `Removal of "${remName}" rejected — kept in baseline scope.`
              : `Removal pending approval (${remName}) — baseline kept until approved.${reasonNote}`;
        result.push({
          id: `tr-${entry.id}-${sc.id}`,
          req_code: targetCode || `REQ-REM-${result.length + 1}`,
          item_id: sc.id,
          field: sc.field,
          field_label: sc.field_label,
          related_deliverable: sc.related_brief_field || sc.field_label,
          priority_level: "high",
          acceptance_criteria:
            decision === "approved" ? "Excluded by approved change order" : "Pending removal sign-off",
          original_sentence:
            sc.related_existing_value
              ? `Baseline: "${sc.related_existing_value}" | Reply removal: "${quoteText}"`
              : `Reply removal request: "${quoteText}"`,
          extracted_requirement: `Remove ${sc.field_label}: ${remName}`,
          classification: decision === "rejected" ? "confirmed" : "unclear",
          supporting_evidence: sc.quote_verified === false ? sc.previous_requirement || null : sc.quote,
          source: sc.quote_span?.source || "reply",
          span_start: sc.quote_span?.start ?? null,
          span_end: sc.quote_span?.end ?? null,
          verification_status:
            decision === "approved"
              ? "user_verified"
              : sc.quote_verified === false
                ? "assumption_unverified"
                : "verified_quote",
          user_review_status:
            decision === "approved"
              ? "confirmed_by_user"
              : decision === "rejected"
                ? "edited_by_user"
                : "pending_review",
          final_decision: finalDec,
          rationale:
            sc.change_reason ||
            sc.exact_change ||
            `Client requested removal of ${remName} in reply.`,
        });
        continue;
      }

      if (cat === "modified_requirement") {
        const existingIdx = targetCode
          ? result.findIndex((e) => (e.req_code || e.item_id) === targetCode && !e.id.startsWith("tr-sc-"))
          : -1;
        const finalDec =
          decision === "approved"
            ? `${sc.updated_requirement || quoteText} (approved change from "${sc.previous_requirement || ""}")`
            : decision === "rejected"
              ? `${sc.previous_requirement || "Baseline"} (change to "${sc.updated_requirement || quoteText}" rejected)`
              : `${sc.previous_requirement || "Baseline"} (pending approval -> "${sc.updated_requirement || quoteText}")`;

        if (existingIdx !== -1 && decision === "approved") {
          result[existingIdx] = {
            ...result[existingIdx],
            final_decision: finalDec,
            user_review_status: "confirmed_by_user",
            verification_status: "user_verified",
            rationale: sc.exact_change || result[existingIdx].rationale,
          };
        } else {
          result.push({
            id: `tr-${entry.id}-${sc.id}`,
            req_code: targetCode || `REQ-MOD-${result.length + 1}`,
            item_id: sc.id,
            field: sc.field,
            field_label: sc.field_label,
            related_deliverable: sc.related_brief_field || sc.field_label,
            priority_level: "high",
            acceptance_criteria:
              decision === "approved"
                ? `Delivered & verified against updated requirement: "${sc.updated_requirement || quoteText}"`
                : "Pending client approval before updating baseline",
            original_sentence: `Previous: "${sc.previous_requirement || ""}" | Reply: "${quoteText}"`,
            extracted_requirement: `Modify ${sc.field_label}: ${sc.previous_requirement || ""} -> ${sc.updated_requirement || quoteText}`,
            classification: decision === "approved" ? "confirmed" : "unclear",
            supporting_evidence: sc.quote,
            source: sc.quote_span?.source || "reply",
            span_start: sc.quote_span?.start ?? null,
            span_end: sc.quote_span?.end ?? null,
            verification_status: decision === "approved" ? "user_verified" : "verified_quote",
            user_review_status: decision === "approved" ? "confirmed_by_user" : "pending_review",
            final_decision: finalDec,
            rationale: sc.exact_change || "Modified requirement in follow-up reply.",
          });
        }
        continue;
      }

      result.push({
        id: `tr-${entry.id}-${sc.id}`,
        req_code: targetCode || `REQ-NEW-${result.length + 1}`,
        item_id: sc.id,
        field: sc.field,
        field_label: sc.field_label,
        related_deliverable: sc.field === "pages_or_scope" ? `Page deliverable: ${quoteText}` : sc.field_label,
        priority_level: "high",
        acceptance_criteria:
          decision === "approved"
            ? `Delivered & verified against client requirement: "${quoteText}"`
            : "Pending client approval (not yet in brief)",
        original_sentence: `Reply (${entry.baselineVersion}): "${quoteText}"`,
        extracted_requirement:
          cat === "new_requirement" ? `Added ${sc.field_label}: ${quoteText}` : `Unclear change: ${quoteText}`,
        classification: decision === "approved" ? "confirmed" : "unclear",
        supporting_evidence: sc.quote,
        source: sc.quote_span?.source || "reply",
        span_start: sc.quote_span?.start ?? null,
        span_end: sc.quote_span?.end ?? null,
        verification_status: decision === "approved" ? "user_verified" : "verified_quote",
        user_review_status:
          decision === "approved"
            ? "confirmed_by_user"
            : decision === "rejected"
              ? "edited_by_user"
              : "pending_review",
        final_decision:
          decision === "approved"
            ? sc.updated_requirement || quoteText
            : decision === "rejected"
              ? `Rejected addition ("${quoteText}") — kept out of brief`
              : `Pending approval ("${quoteText}") — not yet in brief`,
        rationale: sc.exact_change || sc.suggested_response,
      });
    }
  }
  return result;
}

export function gradeLabelForScore(score: number): string {
  if (score >= 80) return "More details confirmed";
  if (score >= 50) return "Clarification recommended";
  return "Significant details unresolved";
}

export function computeEffectiveReadiness(
  baseReadiness: ReadinessScore,
  effectiveBrief: BriefField[]
): ReadinessScore {
  const briefByField = new Map(effectiveBrief.map((f) => [f.field, f]));
  let hasApprovedDelta = false;
  const updatedBreakdown = baseReadiness.breakdown.map((b) => {
    const bf = briefByField.get(b.field);
    if (!bf || !bf.approved_change || b.weight <= 0) return b;
    hasApprovedDelta = true;
    const isNowConfirmed = bf.status === "confirmed" && Boolean(bf.value && bf.value.trim());
    const nextEarned = isNowConfirmed ? b.weight : 0;
    const nextStatus = isNowConfirmed ? ("confirmed" as const) : ("missing" as const);
    return {
      ...b,
      earned: nextEarned,
      status: nextStatus,
    };
  });
  if (!hasApprovedDelta) return baseReadiness;
  const rawTotal = updatedBreakdown.reduce((acc, row) => acc + row.earned, 0);
  const nextScore = Math.max(0, Math.min(100, Math.round(rawTotal)));
  return {
    ...baseReadiness,
    score: nextScore,
    grade_label: gradeLabelForScore(nextScore),
    breakdown: updatedBreakdown,
    delta_summary:
      nextScore !== baseReadiness.score
        ? `${nextScore >= baseReadiness.score ? "+" : ""}${nextScore - baseReadiness.score}: scope approval update`
        : baseReadiness.delta_summary,
  };
}

export function displayBriefFieldValue(field: BriefField): string {
  if (field.value && field.value.trim()) {
    return field.value.trim();
  }
  return field.unclear_hint ? `To be confirmed — ${field.unclear_hint}` : "To be confirmed";
}

export function formatBriefAsText(analysis: AnalyzeResponse): string {
  const today = new Date().toISOString().slice(0, 10);
  const confirmedSummary = analysis.brief
    .filter((f) => f.status === "confirmed" && f.value.trim() && f.field !== "about_client")
    .map((f) => `${f.label}: ${f.value.trim()}`)
    .join(" · ");
  const lines = [
    `DRAFT PROJECT BRIEF — ${today}`,
    "Status: Draft (Confirmed details only; unresolved fields remain 'To be confirmed')",
    "=====================================================================",
    "",
  ];
  if (confirmedSummary) {
    lines.push(`Summary: ${confirmedSummary}`, "");
  }
  for (const field of analysis.brief) {
    const val = displayBriefFieldValue(field);
    const normTag = field.normalized_display ? ` [Normalized: ${field.normalized_display}]` : "";
    const approvedTag = field.approved_change ? " (approved change)" : "";
    const editedTag = field.edited_by_user ? " (edited by you)" : "";
    lines.push(`${field.label}: ${val}${normTag}${approvedTag}${editedTag}`);
  }
  if (analysis.conflicts.length > 0) {
    lines.push("", "POSSIBLE CONFLICTS TO RESOLVE:");
    for (const c of analysis.conflicts) {
      lines.push(`- ${c.field_label}: ${c.summary}`);
    }
  }
  if (analysis.red_flags.length > 0) {
    lines.push("", "RED FLAGS (WATCH OUT FOR):");
    for (const rf of analysis.red_flags) {
      const sev = (rf.severity || "warning").toUpperCase();
      lines.push(`- [${sev}] "${rf.phrase}" — ${rf.reason}`);
    }
  }
  return lines.join("\n");
}

export function computeVersionDiff(
  verA: BriefVersionEntry,
  verB: BriefVersionEntry
): VersionDiffRow[] {
  const mapA = new Map(verA.brief.map((b) => [b.field, b]));
  const mapB = new Map(verB.brief.map((b) => [b.field, b]));
  const seen = new Set<string>();
  const orderedFields: string[] = [];
  for (const b of [...verA.brief, ...verB.brief]) {
    if (!seen.has(b.field)) {
      seen.add(b.field);
      orderedFields.push(b.field);
    }
  }
  return orderedFields.map((field) => {
    const a = mapA.get(field);
    const b = mapB.get(field);
    const beforeValue = a?.value ?? "—";
    const afterValue = b?.value ?? "—";
    const beforeStatus = a?.status ?? "none";
    const afterStatus = b?.status ?? "none";
    const changed = beforeValue !== afterValue || beforeStatus !== afterStatus;
    return {
      field,
      label: b?.label ?? a?.label ?? field,
      beforeValue,
      beforeStatus,
      afterValue,
      afterStatus,
      changed,
    };
  });
}

export function formatBriefAsMarkdown(
  analysis: AnalyzeResponse,
  versions: BriefVersionEntry[] = [],
  diffRows: VersionDiffRow[] = [],
  diffHeading = "",
  options?: {
    projectTitle?: string;
    scopeChanges?: ScopeChangeHistoryEntry[];
  }
): string {
  const titlePrefix = options?.projectTitle ? `${options.projectTitle} — ` : "";
  const rawProv = analysis.verification.provider || "basic";
  const providerDisplay =
    rawProv === "groq"
      ? `Groq${analysis.verification.model_name ? ` (${analysis.verification.model_name})` : ""}`
      : rawProv === "gemini"
        ? `Gemini${analysis.verification.model_name ? ` (${analysis.verification.model_name})` : ""}`
        : "Basic mode: lower accuracy (deterministic rules)";

  const lines = [
    `# ${titlePrefix}Draft Project Brief`,
    "",
    "> **Draft notice:** Generated by BriefReady from verified confirmed details only. Unresolved fields remain marked **To be confirmed** until the client replies.",
    "",
    `- **Provider used:** ${providerDisplay}`,
    `- **Project Readiness:** **${analysis.readiness.score}/${analysis.readiness.max_score}** (${analysis.readiness.grade_label}) — *Decision-support indicator, not a guarantee that a project is safe to accept.*`,
    "",
    "## Brief Summary (Draft)",
    "",
    "| Field | Value | Status |",
    "| --- | --- | --- |",
  ];
  for (const f of analysis.brief) {
    const statusText = f.approved_change
      ? "Confirmed (approved change)"
      : f.status === "confirmed"
        ? "Confirmed"
        : "To be confirmed";
    const val = displayBriefFieldValue(f);
    const normTag = f.normalized_display ? ` *(Normalized: ${f.normalized_display})*` : "";
    lines.push(`| ${f.label} | ${val.replace(/\|/g, "\\|")}${normTag} | ${statusText} |`);
  }

  lines.push("", "## Requirements (Verified Quotes Only)", "");
  lines.push("| ID | Requirement | Status | Verified Quote |");
  lines.push("| --- | --- | --- | --- |");
  for (const it of analysis.review_items) {
    if (it.superseded_by || it.resolved_by_reply) continue;
    const reqId =
      analysis.traceability?.find((t) => t.item_id === it.id)?.req_code || it.id;
    const verifiedQuote =
      it.quote && it.quote_verified !== false && it.status !== "assumption"
        ? `"${it.quote.replace(/\|/g, "\\|")}"`
        : "— (unverified / not stated)";
    const stLabel =
      it.status === "assumption"
        ? "Assumption (quote not verified)"
        : it.display_status || it.status;
    lines.push(`| ${reqId} | ${it.field_label} | ${stLabel} | ${verifiedQuote} |`);
  }

  lines.push("", "## Deliverables & Scope Checklist", "");
  if (analysis.checklist_confirmed.length === 0) {
    lines.push("- [ ] No confirmed deliverables yet");
  } else {
    for (const c of analysis.checklist_confirmed) {
      lines.push(`- [${c.checked ? "x" : " "}] ${c.text}${c.quote ? ` (quote: "${c.quote}")` : ""}`);
    }
  }

  if (analysis.checklist_to_confirm.length > 0) {
    lines.push("", "### Still to Confirm", "");
    for (const t of analysis.checklist_to_confirm) {
      lines.push(`- [ ] ${t.text}`);
    }
  }

  if (analysis.risk_report && analysis.risk_report.items.length > 0) {
    lines.push("", "## Risks", "");
    lines.push("| Priority | Area | Why It Matters | Recommended Action |");
    lines.push("| --- | --- | --- | --- |");
    for (const rk of analysis.risk_report.items) {
      lines.push(
        `| ${rk.severity.toUpperCase()} | ${rk.field_label} | ${rk.why_important.replace(/\|/g, "\\|")} | ${rk.recommended_action.replace(/\|/g, "\\|")} |`
      );
    }
  }

  if (analysis.red_flags.length > 0) {
    lines.push("", "### Watch Out For (Red Flags)", "");
    for (const rf of analysis.red_flags) {
      const sev = (rf.severity || "warning").toUpperCase();
      lines.push(`- [${sev}] "${rf.phrase}" — ${rf.reason}`);
    }
  }

  if (analysis.questions.length > 0) {
    lines.push("", "## Clarifying Questions for Client", "");
    for (const q of analysis.questions) {
      lines.push(`${q.rank}. **[${q.priority.toUpperCase()}]** ${q.question}`);
    }
  }

  if (analysis.conflicts.length > 0) {
    lines.push("", "## Possible Conflicts", "");
    for (const c of analysis.conflicts) {
      lines.push(`- **${c.field_label}**: ${c.summary} (Statement A: "${c.quote_a}" vs Statement B: "${c.quote_b}")`);
    }
  }

  lines.push("", "## Project Readiness Breakdown", "");
  lines.push(
    `**Score:** ${analysis.readiness.score} / ${analysis.readiness.max_score} (${analysis.readiness.grade_label})`
  );
  if (analysis.readiness.penalties.length > 0) {
    lines.push(`- Penalties: ${analysis.readiness.penalties.join(", ")}`);
  }
  lines.push("", "| Decision | Earned | Weight | Status |", "| --- | ---: | ---: | --- |");
  for (const b of analysis.readiness.breakdown) {
    lines.push(`| ${b.label} | ${b.earned} | ${b.weight} | ${b.status} |`);
  }

  const scopeHistory = options?.scopeChanges || [];
  if (scopeHistory.length > 0) {
    lines.push("", "## Scope Change History", "");
    for (const entry of scopeHistory) {
      const modeLbl =
        entry.replyMode === "replace" ? "Replaces the full scope" : "Adds to the original";
      lines.push(`### Check @ ${entry.checkedAt} (${modeLbl} · ${entry.baselineVersion})`);
      for (const sc of entry.response.items || []) {
        const lbl = sc.change_label || sc.classification;
        const decRec = entry.itemDecisions?.[sc.id];
        const statusTxt = isActionableScopeChange(sc)
          ? (decRec?.decision ?? "pending").toUpperCase()
          : "UNCHANGED";
        const tsTxt = decRec?.updatedAt ? ` @ ${decRec.updatedAt}` : "";
        const valDiff = sc.previous_requirement
          ? `"${sc.previous_requirement}" -> "${sc.updated_requirement || "Removed"}"`
          : `"${sc.updated_requirement || sc.quote}"`;
        const quoteNote =
          sc.quote && sc.quote_verified !== false
            ? ` | Client quote: "${sc.quote}"`
            : "";
        const estCost = sc.suggested_cost_impact
          ? (/estimate/i.test(sc.suggested_cost_impact) ? sc.suggested_cost_impact : `${sc.suggested_cost_impact} (estimate)`)
          : "";
        const estTime = sc.suggested_timeline_impact
          ? (/estimate/i.test(sc.suggested_timeline_impact) ? sc.suggested_timeline_impact : `${sc.suggested_timeline_impact} (estimate)`)
          : "";
        lines.push(
          `- **[${lbl}]** ${sc.field_label} (${valDiff})${quoteNote} — Approval: **${statusTxt}**${tsTxt}${estCost ? ` | Cost note: ${estCost}` : ""}${estTime ? ` | Timeline note: ${estTime}` : ""}`
        );
      }
      lines.push("");
    }
  }

  if (versions.length > 0) {
    lines.push("", "## Version Log (Audit Trail)", "");
    lines.push("| Version | Timestamp | Readiness Score |");
    lines.push("| --- | --- | ---: |");
    for (const v of versions) {
      lines.push(`| ${v.label} | ${v.timestamp} | ${v.score}/100 |`);
    }
  }

  if (diffRows.length > 0) {
    lines.push("", `## Field Diff${diffHeading ? ` (${diffHeading})` : ""}`, "");
    lines.push("| Field | Before | After | Changed |");
    lines.push("| --- | --- | --- | --- |");
    for (const d of diffRows) {
      lines.push(
        `| ${d.label} | ${d.beforeValue.replace(/\|/g, "\\|")} | ${d.afterValue.replace(/\|/g, "\\|")} | ${d.changed ? "Yes" : "No"} |`
      );
    }
  }

  return lines.join("\n");
}

export function formatChecklistAsText(analysis: AnalyzeResponse): string {
  const lines = ["CONFIRMED:"];
  if (analysis.checklist_confirmed.length === 0) {
    lines.push("[ ] No confirmed items yet");
  } else {
    for (const c of analysis.checklist_confirmed) {
      lines.push(`[${c.checked ? "x" : " "}] ${c.text}`);
    }
  }
  lines.push("", "TO CONFIRM:");
  if (analysis.checklist_to_confirm.length === 0) {
    lines.push("[x] All key items confirmed");
  } else {
    for (const t of analysis.checklist_to_confirm) {
      lines.push(`[ ] ${t.text}${t.reason ? ` — ${t.reason}` : ""}`);
    }
  }
  if (analysis.red_flags.length > 0) {
    lines.push("", "WATCH OUT FOR:");
    for (const rf of analysis.red_flags) {
      const sev = (rf.severity || "warning").toUpperCase();
      lines.push(`[!] [${sev}] "${rf.phrase}" — ${rf.reason}`);
    }
  }
  return lines.join("\n");
}

export type QuestionTone = "formal_email" | "short_chat" | "numbered_list";

export function formatQuestionsAsText(
  analysis: AnalyzeResponse,
  tone: QuestionTone = "formal_email",
  selectedQuestions?: QuestionItem[],
  useSelectedList = true,
  clientName = "",
  yourName = ""
): string {
  // Always use fixed code templates (never model-authored prose)
  const list = selectedQuestions ?? analysis.questions;
  const tpl = analysis.question_template_parts?.[tone];
  if (!useSelectedList && !clientName.trim() && !yourName.trim() && analysis.question_templates?.[tone]) {
    return analysis.question_templates[tone];
  }
  if (!tpl) {
    return list.map((q, idx) => `${idx + 1}. ${q.question}`).join("\n");
  }
  if (list.length === 0) {
    return tpl.empty_text;
  }

  const cName = clientName.trim();
  const yName = yourName.trim();
  let intro = tpl.intro;
  let outro = tpl.outro;

  if (tone === "formal_email") {
    intro = cName ? intro.replace(/^Hi,/, `Hi ${cName},`) : intro;
    outro = yName ? `${outro}\n${yName}` : outro;
  } else if (tone === "short_chat" && cName) {
    intro = `Hi ${cName} — ${intro.charAt(0).toLowerCase()}${intro.slice(1)}`;
  }

  // Ensure a blank line immediately before the numbered list
  const normalizedIntro = intro.replace(/\n*$/, "\n\n");
  const body = list.map((q, idx) => `${idx + 1}${tpl.item_separator}${q.question}`).join("\n");
  const normalizedOutro = outro ? `\n\n${outro.trim()}` : "";
  return `${normalizedIntro}${body}${normalizedOutro}`.trim();
}
