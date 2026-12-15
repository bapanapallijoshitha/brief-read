import { useEffect, useId, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  Edit3,
  FileText,
  GitCompare,
  HelpCircle,
  Info,
  LayoutGrid,
  Lock,
  MoreHorizontal,
  Printer,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  SAMPLE_PRESETS,
  analyzeRequestApi,
  applyApprovedScopeChanges,
  applyScopeChangesToTraceability,
  computeEffectiveReadiness,
  computeVersionDiff,
  displayBriefFieldValue,
  formatBriefAsMarkdown,
  formatBriefAsText,
  formatChecklistAsText,
  formatQuestionsAsText,
  isActionableScopeChange,
  recomputeApi,
  scopeCheckApi,
  type QuestionTone,
} from "./api";
import {
  MAX_IMPORT_FILE_BYTES,
  buildProjectsExportBundle,
  checkStorageHealth,
  mergeImportedProjects,
  safeStorageGetItem,
  safeStorageRemoveItem,
  safeStorageSetItem,
  validateAndParseProjectsImport,
  type ImportDuplicateResolution,
  type ValidatedImportBundle,
} from "./storage";
import { CopyButton } from "./components/CopyButton";
import { HighlightedText } from "./components/HighlightedText";
import { ProjectDashboard } from "./components/ProjectDashboard";
import { ThemeToggle } from "./components/ThemeToggle";
import {
  ClientApprovalPanel,
  RiskAssessmentPanel,
  ScopeChangeManagementPanel,
  TraceabilityPanel,
} from "./components/WorkspacePanels";
import {
  Badge,
  Button,
  Card,
  Chip,
  Dialog,
  Disclosure,
  EmptyState,
  Popover,
  Skeleton,
  StatusBadge,
  Tabs,
  Toast,
  type SemanticStatus,
} from "./components/ui";
import type {
  AnalyzeResponse,
  ApprovalRecord,
  ApprovalStatus,
  ApprovedBriefLock,
  BriefField,
  BriefVersionEntry,
  ChecklistItem,
  FallbackCode,
  ItemStatus,
  ProjectWorkspace,
  QuestionCategoryGroup,
  QuestionItem,
  RequirementApprovalStatus,
  ReviewItem,
  ScopeChangeHistoryEntry,
  ScopeCheckResponse,
  ScopeItemDecision,
  ScopeReplyMode,
} from "./types";

type TabId =
  | "questions"
  | "review"
  | "traceability"
  | "brief"
  | "risk"
  | "approval"
  | "versions"
  | "scope"
  | "checklist";
type MobileSegment =
  | "input"
  | "questions"
  | "review"
  | "traceability"
  | "brief"
  | "risk"
  | "approval"
  | "versions"
  | "scope"
  | "checklist";
type ReviewFilter = "all" | "red_flags" | "needs_check" | "assumption" | "unclear" | "confirmed" | "superseded" | "missing" | "changed";

const QUESTION_CATEGORY_ORDER: QuestionCategoryGroup[] = [
  "must_answer",
  "technical",
  "design",
  "business",
  "optional",
];

const QUESTION_CATEGORY_TITLES: Record<QuestionCategoryGroup, string> = {
  must_answer: "Must answer before development",
  technical: "Technical clarification",
  design: "Design clarification",
  business: "Business clarification",
  optional: "Optional preferences",
};

const DRAFT_KEY = "briefready-draft-v1";
const LOCKED_BRIEF_KEY = "briefready-approved-brief-v1";
const VERSIONS_KEY = "briefready-versions-v1";
const WORKSPACES_KEY = "briefready-workspaces-v1";
const ACTIVE_WORKSPACE_KEY = "briefready-active-workspace-v1";
const CHECKLIST_TICKS_KEY = "briefready-checklist-ticks-v1";
const NAMES_KEY = "briefready-names-v1";
const TOUR_DONE_KEY = "briefready-tour-done-v1";
const LEGEND_SEEN_KEY = "briefready-legend-seen-v1";
const DISMISSED_NOTICE_KEY = "briefready-dismissed-notice-v1";
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function createBlankProjectWorkspace(name = "Project 1", cName = ""): ProjectWorkspace {
  const now = new Date().toISOString();
  const rand = Math.random().toString(36).slice(2, 7);
  return {
    id: `proj-${Date.now()}-${rand}`,
    name: name.trim() || "Untitled Project",
    clientName: cName.trim(),
    yourName: "",
    archived: false,
    createdAt: now,
    updatedAt: now,
    requestText: "",
    replies: [""],
    analysis: null,
    editableBrief: [],
    editableChecklist: [],
    checkedChecklistMap: {},
    editableQuestions: [],
    versions: [],
    approvalStatus: "draft",
    approvalHistory: [],
    scopeChanges: [],
  };
}

function deriveLockedFromHistory(history: ApprovalRecord[]): ApprovedBriefLock | null {
  const latestApproved = history.find((rec) => rec.status === "approved");
  if (!latestApproved) return null;
  return {
    version: latestApproved.version,
    lockedAt: latestApproved.actedAt,
    brief: latestApproved.briefSnapshot,
  };
}

function loadInitialWorkspaces(legacyDraft: StoredDraft): {
  projects: ProjectWorkspace[];
  activeId: string;
} {
  try {
    const raw = safeStorageGetItem(WORKSPACES_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as ProjectWorkspace[];
      if (Array.isArray(parsed) && parsed.length > 0) {
        const savedActive = safeStorageGetItem(ACTIVE_WORKSPACE_KEY);
        const active = parsed.find((p) => p.id === savedActive) ?? parsed[0];
        return { projects: parsed, activeId: active.id };
      }
    }
  } catch {
    // ignore storage errors
  }
  const initial = createBlankProjectWorkspace("Primary Project", "");
  initial.id = "proj-default";
  initial.requestText = legacyDraft.requestText;
  initial.replies = legacyDraft.replies;
  try {
    const rawLock = safeStorageGetItem(LOCKED_BRIEF_KEY);
    if (rawLock) {
      const parsedLock = JSON.parse(rawLock) as ApprovedBriefLock;
      initial.approvalStatus = "approved";
      initial.approvalHistory = [
        {
          id: "appr-migrated",
          version: parsedLock.version || "v1",
          status: "approved",
          actedAt: parsedLock.lockedAt || new Date().toISOString(),
          reviewerName: "Client",
          note: "Migrated approved brief",
          readinessScore: 0,
          briefSnapshot: parsedLock.brief || [],
        },
      ];
    }
    const rawVers = safeStorageGetItem(VERSIONS_KEY);
    if (rawVers) initial.versions = JSON.parse(rawVers) as BriefVersionEntry[];
  } catch {
    // ignore
  }
  return { projects: [initial], activeId: initial.id };
}

interface StoredDraft {
  hasSavedDraft: boolean;
  requestText: string;
  replies: string[];
  useLlm: boolean;
}

function loadDraft(): StoredDraft {
  try {
    const raw = safeStorageGetItem(DRAFT_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      const parsedReplies = Array.isArray(parsed.replies)
        ? parsed.replies.filter((r: unknown): r is string => typeof r === "string").slice(0, 3)
        : [""];
      const req = typeof parsed.requestText === "string" ? parsed.requestText : "";
      if (req || parsedReplies.some(Boolean)) {
        return {
          hasSavedDraft: Boolean(req.trim()),
          requestText: req,
          replies: parsedReplies.length ? parsedReplies : [""],
          useLlm: typeof parsed.useLlm === "boolean" ? parsed.useLlm : true,
        };
      }
    }
  } catch {
    // ignore storage errors
  }
  return { hasSavedDraft: false, requestText: "", replies: [""], useLlm: true };
}

function saveDraft(draft: { requestText: string; replies: string[]; useLlm: boolean }): {
  saved: boolean;
  error: string | null;
} {
  if (!draft.requestText.trim() && !draft.replies.some((r) => r.trim())) {
    safeStorageRemoveItem(DRAFT_KEY);
    return { saved: false, error: null };
  }
  const res = safeStorageSetItem(DRAFT_KEY, JSON.stringify(draft));
  return { saved: res.ok, error: res.error };
}

function getEffectiveSemanticStatus(item: ReviewItem): SemanticStatus {
  if (item.resolved_by_reply || item.display_status === "resolved_by_reply") return "resolved_by_reply";
  if (item.superseded_by || item.display_status === "superseded") return "superseded";
  if (item.is_context || item.category === "context") return "context";
  if (item.display_status === "needs_check") return "needs_check";
  if (item.status === "assumption" || item.display_status === "assumption") return "assumption";
  if (item.status === "confirmed") return "confirmed";
  if (item.status === "unclear") return "unclear";
  return "missing";
}

function formatOriginLabel(source?: string | null): string {
  if (!source || source === "request") return "Request";
  if (source === "reply_1" || source === "reply") return "Reply 1";
  if (source === "reply_2") return "Reply 2";
  if (source === "reply_3") return "Reply 3";
  return source;
}

function formatAiFallbackNotice(code: FallbackCode): string {
  switch (code) {
    case "quota_exhausted":
      return "Daily AI quota is exhausted — Basic mode (non-AI rules) was used with verified quotes.";
    case "rate_limited":
      return "AI rate limit reached — Basic mode (non-AI rules) was used with verified quotes. Wait a moment before retrying AI.";
    case "service_unavailable":
      return "AI provider is temporarily unavailable — Basic mode (non-AI rules) was used with verified quotes.";
    case "timeout":
      return "AI request timed out — Basic mode (non-AI rules) was used with verified quotes.";
    case "auth":
      return "AI authentication failed (invalid or unauthorized server API key) — Basic mode (non-AI rules) was used with verified quotes.";
    case "invalid_request":
      return "AI request configuration was rejected — Basic mode (non-AI rules) was used with verified quotes.";
    case "model_unavailable":
      return "Configured AI model is currently unavailable — Basic mode (non-AI rules) was used with verified quotes.";
    case "bad_json":
      return "AI returned an unreadable response — Basic mode (non-AI rules) was used with verified quotes.";
    case "no_key":
      return "AI is not set up on this server — Basic mode (non-AI rules) was used with verified quotes.";
    case "disabled":
      return "Basic mode (non-AI rules) is active — results were generated without AI.";
    default:
      return "AI could not finish right now — Basic mode (non-AI rules) was used with verified quotes.";
  }
}

function formatErrorGuidance(err: unknown): {
  title: string;
  body: string;
  code: string;
  retryAfterSec?: number;
} {
  const msg = err instanceof Error ? err.message : "Could not complete analysis.";
  const kind =
    err && typeof err === "object" && "kind" in err
      ? String((err as { kind?: string }).kind)
      : "server";

  if (kind === "rate_limited") {
    return {
      title: "Too many quick checks",
      body: "Wait a moment for the short cooldown, then click Retry.",
      code: "ERR_RATE_LIMIT_429",
      retryAfterSec: 15,
    };
  }
  if (kind === "offline") {
    return {
      title: "Analysis service is waking up or offline",
      body: "Local servers usually start within 5 seconds. Make sure the backend is running on port 8000, then click Retry.",
      code: "ERR_SERVICE_OFFLINE",
    };
  }
  if (kind === "timeout") {
    return {
      title: "Request took too long",
      body: "The message could not finish checking in time. Click Retry, or turn on Basic mode (no AI) beside Analyse.",
      code: "ERR_TIMEOUT_504",
    };
  }
  if (kind === "validation") {
    return {
      title: "Check message length or format",
      body: msg,
      code: "ERR_VALIDATION_422",
    };
  }
  return {
    title: "Could not analyse this message right now",
    body: "Nothing was lost — your draft is saved in this browser. Click Retry to run again.",
    code: "ERR_ANALYZE_500",
  };
}

export default function App() {
  const initial = loadDraft();
  const initialWsBundle = useMemo(() => loadInitialWorkspaces(initial), []);
  const initialActiveProj =
    initialWsBundle.projects.find((p) => p.id === initialWsBundle.activeId) ?? initialWsBundle.projects[0];

  const [projects, setProjects] = useState<ProjectWorkspace[]>(initialWsBundle.projects);
  const [activeProjectId, setActiveProjectId] = useState<string>(initialActiveProj.id);
  const [viewMode, setViewMode] = useState<"workspace" | "dashboard">("workspace");
  const [storageWarning, setStorageWarning] = useState<string | null>(() => {
    const health = checkStorageHealth();
    return health.available ? null : health.error;
  });
  const [importError, setImportError] = useState<string | null>(null);
  const [pendingImport, setPendingImport] = useState<ValidatedImportBundle | null>(null);

  const [requestText, setRequestText] = useState(initialActiveProj.requestText || initial.requestText);
  const [replies, setReplies] = useState<string[]>(
    initialActiveProj.replies?.length ? initialActiveProj.replies : initial.replies
  );
  const [useLlm, setUseLlm] = useState(initial.useLlm);
  const [doNotSendToAi, setDoNotSendToAi] = useState(false);
  const [llmConfigured, setLlmConfigured] = useState<boolean | null>(null);
  const [maxRequestLen, setMaxRequestLen] = useState(15000);
  const [maxReplyLen, setMaxReplyLen] = useState(10000);
  const [draftSavedAt, setDraftSavedAt] = useState<string | null>(null);

  const [hasCompletedFirstAnalysis, setHasCompletedFirstAnalysis] = useState(Boolean(initialActiveProj.analysis));
  const [sourceExpanded, setSourceExpanded] = useState(true);
  const [legendExpanded, setLegendExpanded] = useState(() => !safeStorageGetItem(LEGEND_SEEN_KEY));

  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(initialActiveProj.analysis ?? null);
  const [previousAnalysis, setPreviousAnalysis] = useState<AnalyzeResponse | null>(null);
  const [dismissedConflictIds, setDismissedConflictIds] = useState<Set<string>>(new Set());

  const [editableBrief, setEditableBrief] = useState<BriefField[]>(initialActiveProj.editableBrief ?? []);
  const [briefEdited, setBriefEdited] = useState(false);
  const [editingBriefField, setEditingBriefField] = useState<string | null>(null);
  const [editableChecklist, setEditableChecklist] = useState<ChecklistItem[]>(initialActiveProj.editableChecklist ?? []);
  const [checklistEdited, setChecklistEdited] = useState(false);
  const [checkedChecklistMap, setCheckedChecklistMap] = useState<Record<string, boolean>>(() => {
    try {
      const raw = safeStorageGetItem(CHECKLIST_TICKS_KEY);
      return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
    } catch {
      return {};
    }
  });
  const [editableQuestions, setEditableQuestions] = useState<QuestionItem[]>(initialActiveProj.editableQuestions ?? []);
  const [questionsEdited, setQuestionsEdited] = useState(false);
  const [questionViewMode, setQuestionViewMode] = useState<"ranked" | "grouped">("ranked");

  const [activeTab, setActiveTab] = useState<TabId>("questions");
  const [mobileSegment, setMobileSegment] = useState<MobileSegment>("input");
  const [reviewFilter, setReviewFilter] = useState<ReviewFilter>("all");
  const [questionTone, setQuestionTone] = useState<QuestionTone>("formal_email");
  const [showAllQuestions, setShowAllQuestions] = useState(false);
  const [editingQuestionId, setEditingQuestionId] = useState<string | null>(null);
  const [answeringQuestionId, setAnsweringQuestionId] = useState<string | null>(null);
  const [replyAnnouncement, setReplyAnnouncement] = useState("");
  const [analysisAnnouncement, setAnalysisAnnouncement] = useState("");
  const [clientName, setClientName] = useState(() => {
    try {
      const raw = safeStorageGetItem(NAMES_KEY);
      return raw ? (JSON.parse(raw).clientName || "") : "";
    } catch {
      return "";
    }
  });
  const [yourName, setYourName] = useState(() => {
    try {
      const raw = safeStorageGetItem(NAMES_KEY);
      return raw ? (JSON.parse(raw).yourName || "") : "";
    } catch {
      return "";
    }
  });

  const [activeItemId, setActiveItemId] = useState<string | null>(null);
  const [hoveredItemId, setHoveredItemId] = useState<string | null>(null);
  const [flashedItemId, setFlashedItemId] = useState<string | null>(null);
  const [editingReviewId, setEditingReviewId] = useState<string | null>(null);
  const [hasCopiedQuestions, setHasCopiedQuestions] = useState(false);
  const [hasAddedReply, setHasAddedReply] = useState(false);

  const [loading, setLoading] = useState(false);
  const [refiningWithAi, setRefiningWithAi] = useState(false);
  const [aiRefinedNotice, setAiRefinedNotice] = useState<string | null>(null);
  const [errorInfo, setErrorInfo] = useState<ReturnType<typeof formatErrorGuidance> | null>(null);
  const [rateCountdown, setRateCountdown] = useState<number>(0);

  const [dismissedNoticeKey, setDismissedNoticeKey] = useState<string>(
    () => safeStorageGetItem(DISMISSED_NOTICE_KEY) || ""
  );

  const [toastState, setToastState] = useState<{
    message: string;
    undoAction?: () => void;
  } | null>(null);

  const [tourOpen, setTourOpen] = useState(() => !safeStorageGetItem(TOUR_DONE_KEY));
  const [tourStep, setTourStep] = useState(0);

  const [lockedBrief, setLockedBrief] = useState<ApprovedBriefLock | null>(() =>
    deriveLockedFromHistory(initialActiveProj.approvalHistory ?? [])
  );
  const [approvalStatus, setApprovalStatus] = useState<ApprovalStatus>(initialActiveProj.approvalStatus ?? "draft");
  const [approvalHistory, setApprovalHistory] = useState<ApprovalRecord[]>(initialActiveProj.approvalHistory ?? []);
  const [requirementApprovals, setRequirementApprovals] = useState<Record<string, RequirementApprovalStatus>>(
    initialActiveProj.requirementApprovals ?? {}
  );
  const [scopeChanges, setScopeChanges] = useState<ScopeChangeHistoryEntry[]>(initialActiveProj.scopeChanges ?? []);
  const [scopeReplyMode, setScopeReplyMode] = useState<ScopeReplyMode>(
    initialActiveProj.scopeChanges?.[0]?.replyMode ?? "incremental"
  );
  const [laterMessageText, setLaterMessageText] = useState("");
  const [scopeCheckLoading, setScopeCheckLoading] = useState(false);
  const [scopeCheckError, setScopeCheckError] = useState<string | null>(null);
  const [scopeCheckResult, setScopeCheckResult] = useState<ScopeCheckResponse | null>(
    initialActiveProj.scopeChanges?.[0]?.response ?? null
  );

  const [versions, setVersions] = useState<BriefVersionEntry[]>(initialActiveProj.versions ?? []);
  const [diffFromId, setDiffFromId] = useState("");
  const [diffToId, setDiffToId] = useState("");

  const requestIdRef = useRef(0);
  const abortControllerRef = useRef<AbortController | null>(null);
  const editedReviewMapRef = useRef<Map<string, ReviewItem>>(new Map());
  const lastAnalyzedSignatureRef = useRef("");
  const toastTimerRef = useRef<number | null>(null);
  const lastExportMsRef = useRef(0);
  const lastApprovalMsRef = useRef(0);
  const importBusyRef = useRef(false);
  const scopeCheckBusyRef = useRef(false);
  const analysisInFlightRef = useRef<{ sig: string; startedAt: number } | null>(null);

  const inputSectionRef = useRef<HTMLElement | null>(null);
  const requestTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const replyTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const resultsTopRef = useRef<HTMLElement | null>(null);

  const requestInputId = useId();
  const replyInputId = useId();

  function showToast(message: string, undoAction?: () => void) {
    if (toastTimerRef.current !== null) window.clearTimeout(toastTimerRef.current);
    setToastState({ message, undoAction });
    toastTimerRef.current = window.setTimeout(() => setToastState(null), 5000);
  }

  useEffect(() => {
    const res = safeStorageSetItem(CHECKLIST_TICKS_KEY, JSON.stringify(checkedChecklistMap));
    if (!res.ok && res.error) setStorageWarning(res.error);
  }, [checkedChecklistMap]);

  useEffect(() => {
    const res = safeStorageSetItem(NAMES_KEY, JSON.stringify({ clientName, yourName }));
    if (!res.ok && res.error) setStorageWarning(res.error);
  }, [clientName, yourName]);

  useEffect(() => {
    const draftRes = saveDraft({ requestText, replies, useLlm });
    if (draftRes.error) setStorageWarning(draftRes.error);
    if (draftRes.saved) {
      setDraftSavedAt(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    } else {
      setDraftSavedAt(null);
    }
  }, [requestText, replies, useLlm]);

  // Keep active ProjectWorkspace synced & isolated in localStorage
  useEffect(() => {
    let writeError: string | null = null;
    setProjects((prev) => {
      let updated = false;
      const next = prev.map((proj) => {
        if (proj.id !== activeProjectId) return proj;
        updated = true;
        return {
          ...proj,
          clientName: clientName || proj.clientName,
          yourName: yourName || proj.yourName,
          updatedAt: new Date().toISOString(),
          requestText,
          replies,
          analysis,
          editableBrief,
          editableChecklist,
          checkedChecklistMap,
          editableQuestions,
          versions,
          approvalStatus,
          approvalHistory,
          requirementApprovals,
          scopeChanges,
        };
      });
      if (!updated) return prev;
      const res1 = safeStorageSetItem(WORKSPACES_KEY, JSON.stringify(next));
      const res2 = safeStorageSetItem(ACTIVE_WORKSPACE_KEY, activeProjectId);
      if (!res1.ok) writeError = res1.error;
      else if (!res2.ok) writeError = res2.error;
      return next;
    });
    if (writeError) setStorageWarning(writeError);
  }, [
    activeProjectId,
    requestText,
    replies,
    useLlm,
    clientName,
    analysis,
    editableBrief,
    editableChecklist,
    editableQuestions,
    versions,
    lockedBrief,
    approvalStatus,
    approvalHistory,
    requirementApprovals,
    scopeChanges,
  ]);

  function applyWorkspaceToUi(proj: ProjectWorkspace) {
    abortControllerRef.current?.abort();
    requestIdRef.current++;
    editedReviewMapRef.current.clear();
    lastAnalyzedSignatureRef.current = "";
    setActiveProjectId(proj.id);
    setRequestText(proj.requestText || "");
    setReplies(proj.replies?.length ? proj.replies : [""]);
    setClientName(proj.clientName || "");
    setAnalysis(proj.analysis ?? null);
    setPreviousAnalysis(null);
    setHasCompletedFirstAnalysis(Boolean(proj.analysis));
    setEditableBrief(proj.editableBrief ?? []);
    setEditableChecklist(proj.editableChecklist ?? []);
    setEditableQuestions(proj.editableQuestions ?? []);
    setBriefEdited(false);
    setChecklistEdited(false);
    setQuestionsEdited(false);
    setEditingBriefField(null);
    setEditingReviewId(null);
    setEditingQuestionId(null);
    setAnsweringQuestionId(null);
    setVersions(proj.versions ?? []);
    setApprovalStatus(proj.approvalStatus ?? "draft");
    setApprovalHistory(proj.approvalHistory ?? []);
    setRequirementApprovals(proj.requirementApprovals ?? {});
    setLockedBrief(deriveLockedFromHistory(proj.approvalHistory ?? []));
    setScopeChanges(proj.scopeChanges ?? []);
    setScopeCheckResult(proj.scopeChanges?.[0]?.response ?? null);
    setLaterMessageText("");
    setScopeCheckError(null);
    setErrorInfo(null);
    setAiRefinedNotice(null);
    setActiveTab("questions");
    const saveRes = safeStorageSetItem(ACTIVE_WORKSPACE_KEY, proj.id);
    if (!saveRes.ok && saveRes.error) setStorageWarning(saveRes.error);
  }

  function handleSelectProject(id: string) {
    const target = projects.find((p) => p.id === id);
    if (!target) return;
    if (target.id !== activeProjectId) {
      applyWorkspaceToUi(target);
    }
    setViewMode("workspace");
  }

  function handleCreateProject(name: string, cName: string) {
    const created = createBlankProjectWorkspace(name, cName);
    const nextList = [created, ...projects];
    setProjects(nextList);
    const saveRes = safeStorageSetItem(WORKSPACES_KEY, JSON.stringify(nextList));
    if (!saveRes.ok && saveRes.error) setStorageWarning(saveRes.error);
    applyWorkspaceToUi(created);
    setViewMode("workspace");
    showToast(`Created project "${created.name}"`);
  }

  function handleRenameProject(id: string, name: string, cName: string) {
    let writeErr: string | null = null;
    setProjects((prev) => {
      const next = prev.map((p) =>
        p.id === id ? { ...p, name: name.trim() || p.name, clientName: cName.trim(), updatedAt: new Date().toISOString() } : p
      );
      const res = safeStorageSetItem(WORKSPACES_KEY, JSON.stringify(next));
      if (!res.ok) writeErr = res.error;
      return next;
    });
    if (writeErr) setStorageWarning(writeErr);
    if (id === activeProjectId) setClientName(cName.trim());
    showToast("Project updated");
  }

  function handleToggleArchiveProject(id: string) {
    let writeErr: string | null = null;
    setProjects((prev) => {
      const next = prev.map((p) =>
        p.id === id ? { ...p, archived: !p.archived, updatedAt: new Date().toISOString() } : p
      );
      const res = safeStorageSetItem(WORKSPACES_KEY, JSON.stringify(next));
      if (!res.ok) writeErr = res.error;
      return next;
    });
    if (writeErr) setStorageWarning(writeErr);
  }

  function handleDeleteProject(id: string) {
    const remaining = projects.filter((p) => p.id !== id);
    const nextList = remaining.length > 0 ? remaining : [createBlankProjectWorkspace("Primary Project", "")];
    setProjects(nextList);
    const saveRes = safeStorageSetItem(WORKSPACES_KEY, JSON.stringify(nextList));
    if (!saveRes.ok && saveRes.error) setStorageWarning(saveRes.error);
    if (id === activeProjectId) {
      const fallback = nextList.find((p) => !p.archived) ?? nextList[0];
      applyWorkspaceToUi(fallback);
    }
    showToast("Project deleted");
  }

  function handleExportAllProjectsJson() {
    const now = Date.now();
    if (now - lastExportMsRef.current < 500) return;
    lastExportMsRef.current = now;
    const bundle = buildProjectsExportBundle(projects);
    const json = JSON.stringify(bundle, null, 2);
    const blob = new Blob([json], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const dateSlug = new Date().toISOString().slice(0, 10);
    link.download = `briefready-projects-${dateSlug}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    showToast(`Exported ${bundle.projects.length} project(s) as JSON`);
  }

  function finalizeProjectsImport(
    validated: ValidatedImportBundle,
    resolution: ImportDuplicateResolution
  ) {
    if (importBusyRef.current) return;
    importBusyRef.current = true;
    try {
      const { merged, importedCount, skippedCount } = mergeImportedProjects(
        projects,
        validated.bundle.projects,
        resolution
      );
      setProjects(merged);
      const saveRes = safeStorageSetItem(WORKSPACES_KEY, JSON.stringify(merged));
      if (!saveRes.ok && saveRes.error) setStorageWarning(saveRes.error);
      setPendingImport(null);
      setImportError(null);
      if (importedCount === 0 && skippedCount > 0) {
        showToast(`Skipped ${skippedCount} duplicate project(s)`);
      } else if (skippedCount > 0) {
        showToast(`Imported ${importedCount} project(s), skipped ${skippedCount} duplicate(s)`);
      } else {
        showToast(`Imported ${importedCount} project(s)`);
      }
    } finally {
      window.setTimeout(() => {
        importBusyRef.current = false;
      }, 300);
    }
  }

  async function handleImportJsonFile(file: File) {
    setImportError(null);
    if (file.size > MAX_IMPORT_FILE_BYTES) {
      const msg = "Import rejected: file exceeds the 5 MB size limit.";
      setImportError(msg);
      showToast(msg);
      return;
    }
    let rawText = "";
    try {
      rawText = await file.text();
    } catch {
      const msg = "Could not read the selected JSON file.";
      setImportError(msg);
      showToast(msg);
      return;
    }
    const validation = validateAndParseProjectsImport(rawText, projects);
    if (!validation.ok) {
      setImportError(validation.error);
      showToast(validation.error);
      return;
    }
    if (validation.duplicateIds.length > 0 || validation.duplicateNames.length > 0) {
      setPendingImport(validation);
      return;
    }
    finalizeProjectsImport(validation, "skip");
  }

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!data) return;
        if (typeof data.llm_configured === "boolean") setLlmConfigured(data.llm_configured);
        if (typeof data.max_request_length === "number") setMaxRequestLen(data.max_request_length);
        if (typeof data.max_reply_length === "number") setMaxReplyLen(data.max_reply_length);
      })
      .catch(() => setLlmConfigured(null));
  }, []);

  useEffect(() => {
    if (rateCountdown <= 0) return;
    const t = window.setTimeout(() => setRateCountdown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [rateCountdown]);

  function recordBriefVersion(label: string, score: number, briefSnapshot: BriefField[]) {
    const entry: BriefVersionEntry = {
      id: label.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
      label,
      timestamp: new Date().toISOString(),
      score,
      brief: briefSnapshot.map((b) => ({ ...b, quotes: [...b.quotes] })),
    };
    setVersions((prev) => {
      const next = [...prev.filter((v) => v.id !== entry.id), entry];
      safeStorageSetItem(VERSIONS_KEY, JSON.stringify(next));
      return next;
    });
  }

  function syncOutputsFromAnalysis(next: AnalyzeResponse, forceRebuild = false) {
    const savedScrollY = typeof window !== "undefined" ? window.scrollY : 0;
    let finalNext = next;
    if (!forceRebuild && editedReviewMapRef.current.size > 0) {
      const mergedItems = next.review_items.map((item) => {
        const key = `${item.field}::${item.quote || ""}`;
        const edited = editedReviewMapRef.current.get(item.id) || editedReviewMapRef.current.get(key);
        return edited
          ? { ...edited, id: item.id, detected_by: "user" as const, source: "user" as const }
          : item;
      });
      finalNext = { ...next, review_items: mergedItems };
    }
    setAnalysis(finalNext);
    if (forceRebuild || !briefEdited) {
      setEditableBrief(finalNext.brief);
      setBriefEdited(false);
    }
    if (forceRebuild || !checklistEdited) {
      setEditableChecklist(
        finalNext.checklist_confirmed.map((c) => ({
          ...c,
          checked: checkedChecklistMap[c.id] ?? c.checked,
        }))
      );
      setChecklistEdited(false);
    }
    if (forceRebuild || !questionsEdited) {
      setEditableQuestions(finalNext.questions);
      setQuestionsEdited(false);
    }
    const actItems = finalNext.review_items.filter(
      (i) => !i.superseded_by && !i.resolved_by_reply && !i.is_context && i.category !== "context"
    );
    const cCnt = actItems.filter((i) => i.status === "confirmed" && !i.negation_detected && i.display_status !== "needs_check").length;
    const aCnt = actItems.filter((i) => i.status === "assumption").length;
    const uCnt = actItems.filter((i) => i.status === "unclear" || i.display_status === "needs_check").length;
    const mCnt = actItems.filter((i) => i.status === "missing").length;
    const rfCnt = finalNext.red_flags.length;
    setAnalysisAnnouncement(
      `${actItems.length} items: ${cCnt} confirmed, ${aCnt} assumptions, ${uCnt} unclear, ${mCnt} missing, ${rfCnt} red flags`
    );
    if (typeof window !== "undefined") {
      window.requestAnimationFrame(() => window.scrollTo({ top: savedScrollY }));
    }
  }

  async function runAnalysis(options?: {
    req?: string;
    reps?: string[];
    isReplyUpdate?: boolean;
    forceRebuildOutputs?: boolean;
    initialTab?: TabId;
  }): Promise<AnalyzeResponse | null> {
    const req = (options?.req ?? requestText).trim();
    const activeReplies = (options?.reps ?? replies)
      .map((r) => r.trim())
      .filter(Boolean)
      .slice(0, 3);

    if (!req) {
      setErrorInfo({
        title: "Add a client message first",
        body: "Paste a short email, chat, or choose one of the sample messages below.",
        code: "ERR_EMPTY_INPUT",
      });
      showToast("Add a client message first");
      return null;
    }

    const sig = JSON.stringify({ req, activeReplies });
    if (
      analysisInFlightRef.current &&
      analysisInFlightRef.current.sig === sig &&
      Date.now() - analysisInFlightRef.current.startedAt < 1000
    ) {
      return null;
    }
    analysisInFlightRef.current = { sig, startedAt: Date.now() };
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;
    const myReqId = ++requestIdRef.current;
    lastAnalyzedSignatureRef.current = sig;

    setErrorInfo(null);
    setRateCountdown(0);
    setAiRefinedNotice(null);
    setLoading(true);
    setRefiningWithAi(false);
    setDismissedConflictIds(new Set());

    const prevForDiff = options?.isReplyUpdate ? (analysis ?? null) : null;
    if (options?.isReplyUpdate && analysis) {
      setPreviousAnalysis(analysis);
    } else if (activeReplies.length === 0) {
      setPreviousAnalysis(null);
    }

    const shouldTryLlm = useLlm && !doNotSendToAi && llmConfigured !== false;
    const wasFirst = !hasCompletedFirstAnalysis;

    try {
      const fastResult = await analyzeRequestApi(
        {
          request_text: req,
          replies: activeReplies,
          use_llm: false,
          previous_analysis: prevForDiff,
        },
        controller.signal
      );
      if (requestIdRef.current !== myReqId || controller.signal.aborted) {
        analysisInFlightRef.current = null;
        return null;
      }

      analysisInFlightRef.current = null;
      setLoading(false);
      setHasCompletedFirstAnalysis(true);
      safeStorageSetItem(LEGEND_SEEN_KEY, "1");
      setLegendExpanded(false);

      syncOutputsFromAnalysis(fastResult, options?.forceRebuildOutputs);
      if (lockedBrief && options?.isReplyUpdate) {
        // Preserve locked approved baseline until individual scope changes are explicitly approved.
        setEditableBrief(lockedBrief.brief);
      }
      if (activeReplies.length > 0) {
        setHasAddedReply(true);
        if (fastResult.reply_summary?.summary_text) {
          setReplyAnnouncement(fastResult.reply_summary.summary_text);
        }
        const latestReply = activeReplies[activeReplies.length - 1];
        if (latestReply && !scopeChanges.some((sc) => sc.message.trim() === latestReply.trim())) {
          void (async () => {
            try {
              const baselineResp = prevForDiff
                ? prevForDiff
                : await analyzeRequestApi(
                    { request_text: req, replies: [], use_llm: false },
                    controller.signal
                  );
              if (controller.signal.aborted) return;
              const baselineBrief = lockedBrief
                ? applyApprovedScopeChanges(lockedBrief.brief, scopeChanges)
                : baselineResp.brief;
              const baselineVer = lockedBrief ? lockedBrief.version : "v1";
              const scRes = await scopeCheckApi({
                confirmed_brief: baselineBrief,
                new_message: latestReply,
                brief_version: baselineVer,
                reply_mode: scopeReplyMode,
                baseline_requirements: baselineResp.traceability ?? [],
                use_llm: false,
              });
              if (controller.signal.aborted) return;
              setScopeCheckResult(scRes);
              if (scRes.changes_existing_count > 0 || (scRes.removed_count ?? 0) > 0) {
                // Keep confirmed baseline values until client approves modifications/removals in the Scope tab.
                setEditableBrief(baselineBrief);
              }
              const nowIso = new Date().toISOString();
              const initialDecisions: Record<string, { decision: ScopeItemDecision; updatedAt: string }> = {};
              for (const sc of scRes.items || []) {
                if (isActionableScopeChange(sc)) {
                  initialDecisions[sc.id] = { decision: "pending", updatedAt: nowIso };
                }
              }
              const entry: ScopeChangeHistoryEntry = {
                id: `sc-${Date.now()}`,
                checkedAt: nowIso,
                message: latestReply,
                baselineVersion: baselineVer,
                replyMode: scopeReplyMode,
                response: scRes,
                itemDecisions: initialDecisions,
                decisionLog: [],
              };
              setScopeChanges((prev) =>
                prev.some((e) => e.message.trim() === latestReply.trim()) ? prev : [entry, ...prev]
              );
            } catch {
              // Non-blocking background sync for left-column reply updates
            }
          })();
        }
      }
      recordBriefVersion(
        activeReplies.length === 0 ? "v1 (initial)" : `reply ${activeReplies.length}`,
        fastResult.readiness.score,
        fastResult.brief
      );

      if (wasFirst && !options?.isReplyUpdate) {
        const nextTab = options?.initialTab ?? (fastResult.questions.length > 0 ? "questions" : "review");
        setActiveTab(nextTab);
        if (window.innerWidth < 960) {
          setMobileSegment(nextTab);
        }
      }

      let finalResponse: AnalyzeResponse = fastResult;
      if (shouldTryLlm) {
        setRefiningWithAi(true);
        try {
          const hybridResult = await analyzeRequestApi(
            {
              request_text: req,
              replies: activeReplies,
              use_llm: true,
              previous_analysis: prevForDiff,
            },
            controller.signal
          );
          if (requestIdRef.current === myReqId && !controller.signal.aborted) {
            if (hybridResult.verification.llm_succeeded && hybridResult.verification.analysis_mode === "hybrid") {
              finalResponse = hybridResult;
              const fastMap = new Map(
                fastResult.review_items.map((it) => [`${it.field}::${it.quote || ""}`, it.status])
              );
              const changedCount = hybridResult.review_items.filter((it) => {
                if (it.source === "model" || it.detected_by === "llm") return true;
                const prevSt = fastMap.get(`${it.field}::${it.quote || ""}`);
                return prevSt !== undefined && prevSt !== it.status;
              }).length;
              syncOutputsFromAnalysis(hybridResult, false);
              if (lockedBrief && options?.isReplyUpdate) {
                setEditableBrief(lockedBrief.brief);
              }
              recordBriefVersion(
                activeReplies.length === 0 ? "v1 (initial)" : `reply ${activeReplies.length}`,
                hybridResult.readiness.score,
                hybridResult.brief
              );
              if (hybridResult.verification.provider === "gemini" && hybridResult.verification.fallback_used) {
                showToast("Groq unavailable; switched to Gemini");
              } else if (changedCount > 0) {
                setAiRefinedNotice(`AI refined ${changedCount} item${changedCount === 1 ? "" : "s"}`);
              }
            } else {
              finalResponse = { ...fastResult, verification: hybridResult.verification };
              syncOutputsFromAnalysis(finalResponse, false);
              if (lockedBrief && options?.isReplyUpdate) {
                setEditableBrief(lockedBrief.brief);
              }
              if (hybridResult.verification.fallback_used) {
                showToast("AI unavailable; switched to Basic mode (lower accuracy)");
              }
            }
          }
        } catch (stage2Err) {
          if (
            requestIdRef.current === myReqId &&
            !controller.signal.aborted &&
            !(stage2Err instanceof Error && "kind" in stage2Err && (stage2Err as { kind?: string }).kind === "aborted")
          ) {
            const errKind =
              stage2Err && typeof stage2Err === "object" && "kind" in stage2Err
                ? String((stage2Err as { kind?: string }).kind)
                : "other";
            const mappedCode: FallbackCode =
              errKind === "timeout"
                ? "timeout"
                : errKind === "rate_limited"
                  ? "rate_limited"
                  : errKind === "validation"
                    ? "invalid_request"
                    : "other";
            finalResponse = {
              ...fastResult,
              verification: {
                ...fastResult.verification,
                llm_attempted: true,
                llm_succeeded: false,
                analysis_mode: "hybrid_fallback",
                provider: "basic",
                fallback_used: true,
                fallback_code: mappedCode,
                fallback_reason: formatAiFallbackNotice(mappedCode),
              },
            };
            syncOutputsFromAnalysis(finalResponse, false);
            showToast("AI unavailable; switched to Basic mode (lower accuracy)");
          }
        } finally {
          if (requestIdRef.current === myReqId) setRefiningWithAi(false);
        }
      }
      return finalResponse;
    } catch (err) {
      analysisInFlightRef.current = null;
      if (
        requestIdRef.current !== myReqId ||
        controller.signal.aborted ||
        (err instanceof Error && "kind" in err && (err as { kind?: string }).kind === "aborted")
      ) {
        return null;
      }
      setLoading(false);
      const parsedErr = formatErrorGuidance(err);
      setErrorInfo(parsedErr);
      showToast(`${parsedErr.title}: ${parsedErr.body}`);
      if (parsedErr.retryAfterSec) setRateCountdown(parsedErr.retryAfterSec);
      return null;
    }
  }

  useEffect(() => {
    if (initial.hasSavedDraft && initial.requestText.trim()) {
      void runAnalysis({ forceRebuildOutputs: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Debounced live re-analysis after first analysis
  useEffect(() => {
    const req = requestText.trim();
    const activeReplies = replies.map((r) => r.trim()).filter(Boolean).slice(0, 3);
    const sig = JSON.stringify({ req, activeReplies });
    if (!hasCompletedFirstAnalysis || !req || sig === lastAnalyzedSignatureRef.current) return;
    abortControllerRef.current?.abort();
    const timer = window.setTimeout(() => {
      void runAnalysis({ req, reps: activeReplies, isReplyUpdate: activeReplies.length > 0 });
    }, 500);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestText, replies, hasCompletedFirstAnalysis]);

  async function handleDismissConflict(conflictId: string) {
    if (!analysis) return;
    const nextDismissed = new Set(dismissedConflictIds);
    nextDismissed.add(conflictId);
    setDismissedConflictIds(nextDismissed);
    try {
      const recomputed = await recomputeApi({
        request_text: analysis.normalized_request,
        reply_text: analysis.normalized_reply,
        replies: analysis.normalized_replies,
        items: analysis.review_items,
        analysis,
        dismissed_conflict_ids: Array.from(nextDismissed),
        previous_analysis: previousAnalysis,
      });
      syncOutputsFromAnalysis(recomputed, true);
    } catch {
      // handled silently
    }
  }

  async function handleDismissUnclearItem(itemId: string) {
    if (!analysis) return;
    const previousItems = analysis.review_items;
    const updatedItems = previousItems.filter((item) => item.id !== itemId);
    try {
      const recomputed = await recomputeApi({
        request_text: analysis.normalized_request,
        reply_text: analysis.normalized_reply,
        replies: analysis.normalized_replies,
        items: updatedItems,
        analysis,
        dismissed_conflict_ids: Array.from(dismissedConflictIds),
        previous_analysis: previousAnalysis ?? analysis,
      });
      syncOutputsFromAnalysis(recomputed, true);
      showToast("Item dismissed", () => {
        void recomputeApi({
          request_text: analysis.normalized_request,
          reply_text: analysis.normalized_reply,
          replies: analysis.normalized_replies,
          items: previousItems,
          analysis,
          dismissed_conflict_ids: Array.from(dismissedConflictIds),
          previous_analysis: previousAnalysis,
        }).then((restored) => syncOutputsFromAnalysis(restored, true));
      });
    } catch {
      setAnalysis({ ...analysis, review_items: updatedItems });
    }
  }

  async function handleUpdateReviewItem(
    itemId: string,
    patch: Partial<Pick<ReviewItem, "status" | "summary" | "quote">>
  ) {
    if (!analysis) return;
    const updatedItems = analysis.review_items.map((item) => {
      if (item.id !== itemId) return item;
      const nextStatus = patch.status ?? item.status;
      const editedItem: ReviewItem = {
        ...item,
        ...patch,
        display_status: nextStatus,
        quote_verified: nextStatus === "assumption" ? false : true,
        quote_flag: nextStatus === "assumption" ? item.quote_flag || "quote not verified" : null,
        original_status: item.original_status ?? item.status,
        original_summary: item.original_summary ?? item.summary,
        original_quote: item.original_quote !== undefined ? item.original_quote : item.quote,
        original_detected_by: item.original_detected_by ?? item.detected_by,
        detected_by: "user",
        source: "user",
        needs_user_check: false,
      };
      editedReviewMapRef.current.set(item.id, editedItem);
      editedReviewMapRef.current.set(`${item.field}::${item.quote || ""}`, editedItem);
      return editedItem;
    });

    try {
      const recomputed = await recomputeApi({
        request_text: analysis.normalized_request,
        reply_text: analysis.normalized_reply,
        replies: analysis.normalized_replies,
        items: updatedItems,
        analysis,
        dismissed_conflict_ids: Array.from(dismissedConflictIds),
        previous_analysis: previousAnalysis ?? analysis,
      });
      syncOutputsFromAnalysis(recomputed, true);
    } catch {
      setAnalysis({ ...analysis, review_items: updatedItems });
    }
    setEditingReviewId(null);
  }

  async function handleSaveBriefFieldEdit(bf: BriefField, nextVal: string) {
    const cleaned = nextVal.trim();
    setBriefEdited(true);
    setEditableBrief((prev) =>
      prev.map((row) =>
        row.field === bf.field
          ? {
              ...row,
              value: cleaned,
              status: cleaned ? "confirmed" : "to_be_confirmed",
              edited_by_user: true,
            }
          : row
      )
    );
    setEditingBriefField(null);

    if (!analysis) return;
    let updatedAny = false;
    const updatedItems = analysis.review_items.map((item) => {
      if (item.field !== bf.field || item.superseded_by) return item;
      if (!updatedAny) {
        updatedAny = true;
        const editedItem: ReviewItem = {
          ...item,
          status: cleaned ? "confirmed" : "missing",
          display_status: cleaned ? "confirmed" : "missing",
          quote: cleaned || null,
          summary: cleaned ? `${item.field_label}: confirmed` : `Not stated: ${item.field_label}`,
          detected_by: "user",
          source: "user",
          needs_user_check: false,
          disagreement: false,
          conflict_reason: null,
          original_status: item.original_status ?? item.status,
          original_summary: item.original_summary ?? item.summary,
          original_quote: item.original_quote !== undefined ? item.original_quote : item.quote,
          original_detected_by: item.original_detected_by ?? item.detected_by,
        };
        editedReviewMapRef.current.set(item.id, editedItem);
        editedReviewMapRef.current.set(`${item.field}::${item.quote || ""}`, editedItem);
        return editedItem;
      }
      return item;
    });

    if (!updatedAny && cleaned) {
      updatedItems.push({
        id: `user-${bf.field}-${Date.now()}`,
        category: "deliverable",
        field: bf.field,
        field_label: bf.label,
        status: "confirmed",
        display_status: "confirmed",
        summary: `${bf.label}: confirmed`,
        quote: cleaned,
        quote_span: null,
        detected_by: "user",
        source: "user",
        note: "Added by you in Draft Brief",
        negation_detected: false,
        disagreement: false,
        confidence: "high",
        needs_user_check: false,
        rule_id: null,
        change_type: "unchanged",
        previous_status: null,
      });
    }

    try {
      const recomputed = await recomputeApi({
        request_text: analysis.normalized_request,
        reply_text: analysis.normalized_reply,
        replies: analysis.normalized_replies,
        items: updatedItems,
        analysis,
        dismissed_conflict_ids: Array.from(dismissedConflictIds),
        previous_analysis: previousAnalysis ?? analysis,
      });
      syncOutputsFromAnalysis(recomputed, true);
    } catch {
      // Keep local brief edit if recompute fails offline
    }
  }

  function handleJumpToHighlight(itemId: string) {
    setActiveItemId(itemId);
    setSourceExpanded(true);
    setFlashedItemId(itemId);
    if (window.innerWidth < 960) setMobileSegment("input");
    window.setTimeout(() => {
      const el = document.getElementById(`hl-quote-${itemId}`);
      el?.scrollIntoView({ behavior: "smooth", block: "center" });
      el?.focus({ preventScroll: true });
    }, 50);
    window.setTimeout(() => setFlashedItemId((cur) => (cur === itemId ? null : cur)), 850);
  }

  function handleJumpToReviewCard(itemId: string) {
    setActiveItemId(itemId);
    setActiveTab("review");
    setReviewFilter(itemId.startsWith("rf-") || itemId.startsWith("sp-") ? "red_flags" : "all");
    if (window.innerWidth < 960) setMobileSegment("review");
    window.setTimeout(() => {
      const card = document.getElementById(`review-card-${itemId}`);
      card?.scrollIntoView({ behavior: "smooth", block: "center" });
      card?.focus({ preventScroll: true });
    }, 50);
  }

  function handleJumpToQuestion(questionId: string) {
    setActiveTab("questions");
    if (window.innerWidth < 960) setMobileSegment("questions");
    const qIdx = editableQuestions.findIndex((q) => q.id === questionId);
    if (qIdx >= defaultCap) setShowAllQuestions(true);
    window.setTimeout(() => {
      const el = document.getElementById(`question-card-${questionId}`);
      el?.scrollIntoView({ behavior: "smooth", block: "center" });
      el?.focus({ preventScroll: true });
    }, 60);
  }

  function handleClearAllData() {
    const snapReq = requestText;
    const snapReplies = [...replies];
    const snapAnalysis = analysis;
    const snapVersions = [...versions];
    const snapLock = lockedBrief;

    abortControllerRef.current?.abort();
    requestIdRef.current++;
    editedReviewMapRef.current.clear();
    lastAnalyzedSignatureRef.current = "";

    setRequestText("");
    setReplies([""]);
    setAnalysis(null);
    setPreviousAnalysis(null);
    setHasCompletedFirstAnalysis(false);
    setHasCopiedQuestions(false);
    setHasAddedReply(false);
    setEditingBriefField(null);
    setEditableBrief([]);
    setEditableChecklist([]);
    setEditableQuestions([]);
    setLockedBrief(null);
    setApprovalStatus("draft");
    setApprovalHistory([]);
    setRequirementApprovals({});
    setScopeChanges([]);
    setVersions([]);
    setScopeCheckResult(null);
    setLaterMessageText("");
    setErrorInfo(null);
    setAiRefinedNotice(null);
    safeStorageRemoveItem(DRAFT_KEY);
    safeStorageRemoveItem(LOCKED_BRIEF_KEY);
    safeStorageRemoveItem(VERSIONS_KEY);

    showToast("All browser data cleared", () => {
      setRequestText(snapReq);
      setReplies(snapReplies);
      setAnalysis(snapAnalysis);
      setVersions(snapVersions);
      setLockedBrief(snapLock);
      if (snapAnalysis) {
        setHasCompletedFirstAnalysis(true);
        setEditableBrief(snapAnalysis.brief);
        setEditableChecklist(snapAnalysis.checklist_confirmed);
        setEditableQuestions(snapAnalysis.questions);
      }
      if (snapVersions.length) safeStorageSetItem(VERSIONS_KEY, JSON.stringify(snapVersions));
      if (snapLock) safeStorageSetItem(LOCKED_BRIEF_KEY, JSON.stringify(snapLock));
    });
  }

  async function handleLoadPreset(presetId: string) {
    const preset = SAMPLE_PRESETS.find((p) => p.id === presetId);
    if (!preset) return;
    editedReviewMapRef.current.clear();
    setVersions([]);
    setHasCopiedQuestions(false);
    setHasAddedReply(false);
    setEditingBriefField(null);
    setApprovalStatus("draft");
    setApprovalHistory([]);
    setLockedBrief(null);
    setScopeChanges([]);
    setScopeCheckResult(null);
    setScopeCheckError(null);
    setScopeReplyMode("incremental");
    setLaterMessageText(preset.scopeReply || "");
    setRequestText(preset.request);
    setReplies([""]);
    setBriefEdited(false);
    setChecklistEdited(false);
    setQuestionsEdited(false);

    const res = await runAnalysis({
      req: preset.request,
      reps: [],
      isReplyUpdate: false,
      forceRebuildOutputs: true,
      initialTab: preset.scopeReply ? "scope" : undefined,
    });
    if (!res || !preset.scopeReply) return;

    const decidedAt = new Date().toISOString();
    const snapshot = res.brief.map((b) => ({ ...b, quotes: [...b.quotes] }));
    const lockRec: ApprovalRecord = {
      id: `appr-${Date.now()}`,
      version: "v1",
      status: "approved",
      actedAt: decidedAt,
      reviewerName: clientName.trim() || "Client",
      note: "Sample baseline locked automatically",
      readinessScore: res.readiness.score,
      briefSnapshot: snapshot,
    };
    const stamped: ApprovedBriefLock = {
      version: "v1",
      lockedAt: decidedAt,
      brief: snapshot,
    };
    setApprovalStatus("approved");
    setApprovalHistory([lockRec]);
    setLockedBrief(stamped);
    recordBriefVersion("approved (v1)", res.readiness.score, snapshot);

    setScopeCheckLoading(true);
    try {
      const scRes = await scopeCheckApi({
        confirmed_brief: snapshot,
        new_message: preset.scopeReply,
        brief_version: "v1",
        reply_mode: "incremental",
        baseline_requirements: res.traceability ?? [],
        use_llm: false,
      });
      setScopeCheckResult(scRes);
      const initialDecisions: Record<string, { decision: ScopeItemDecision; updatedAt: string }> = {};
      const nowIso = new Date().toISOString();
      for (const sc of scRes.items || []) {
        if (isActionableScopeChange(sc)) {
          initialDecisions[sc.id] = { decision: "pending", updatedAt: nowIso };
        }
      }
      const historyEntry: ScopeChangeHistoryEntry = {
        id: `sc-${Date.now()}`,
        checkedAt: nowIso,
        message: preset.scopeReply,
        baselineVersion: "v1",
        replyMode: "incremental",
        response: scRes,
        itemDecisions: initialDecisions,
        decisionLog: [],
      };
      setScopeChanges([historyEntry]);
      setActiveTab("scope");
      if (window.innerWidth < 960) setMobileSegment("scope");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not check sample scope reply.";
      setScopeCheckError(msg);
      showToast(msg);
    } finally {
      setScopeCheckLoading(false);
    }
  }

  async function handleSubmitQuestionAnswer(answerText: string) {
    const cleaned = answerText.trim();
    if (!cleaned) return;
    let nextReplies = [...replies];
    const emptyIdx = nextReplies.findIndex((r) => !r.trim());
    if (emptyIdx >= 0) {
      nextReplies[emptyIdx] = cleaned;
    } else if (nextReplies.length < 3) {
      nextReplies = [...nextReplies, cleaned];
    } else {
      nextReplies[2] = `${nextReplies[2].trim()}\n${cleaned}`;
    }
    setReplies(nextReplies);
    setAnsweringQuestionId(null);
    await runAnalysis({
      req: requestText,
      reps: nextReplies.map((r) => r.trim()).filter(Boolean),
      isReplyUpdate: true,
      forceRebuildOutputs: true,
    });
  }

  function handleFillSampleReply() {
    const match = SAMPLE_PRESETS.find((p) => p.request.trim() === requestText.trim() && p.reply);
    const sampleReply =
      match?.reply || "5 pages, we will send the text and photos, need it live by 20 December.";
    setReplies([sampleReply]);
    void runAnalysis({
      req: requestText,
      reps: [sampleReply],
      isReplyUpdate: true,
      forceRebuildOutputs: true,
    });
  }

  function handleRecordApprovalDecision(status: ApprovalStatus, reviewerName: string, note: string) {
    if (!effectiveBrief.length) return;
    const now = Date.now();
    if (now - lastApprovalMsRef.current < 500) return;
    lastApprovalMsRef.current = now;
    const nextVersionNum = approvalHistory.length + 1;
    const versionTag = `v${nextVersionNum}`;
    const decidedAt = new Date().toISOString();
    const scoreNow = analysis?.readiness.score ?? 0;
    const snapshot = effectiveBrief.map((b) => ({ ...b, quotes: [...b.quotes] }));
    const record: ApprovalRecord = {
      id: `appr-${Date.now()}`,
      version: versionTag,
      status,
      actedAt: decidedAt,
      reviewerName: reviewerName.trim() || "Client",
      note: note.trim(),
      readinessScore: scoreNow,
      briefSnapshot: snapshot,
    };
    setApprovalStatus(status);
    setApprovalHistory((prev) => [record, ...prev]);

    if (status === "approved") {
      const stamped: ApprovedBriefLock = {
        version: versionTag,
        lockedAt: decidedAt,
        brief: snapshot,
      };
      setLockedBrief(stamped);
      const lockRes = safeStorageSetItem(LOCKED_BRIEF_KEY, JSON.stringify(stamped));
      if (!lockRes.ok && lockRes.error) setStorageWarning(lockRes.error);
      recordBriefVersion(`approved (${versionTag})`, scoreNow, snapshot);
      showToast(`Brief approved & locked as ${versionTag} baseline`);
    } else if (status === "changes_requested") {
      recordBriefVersion(`changes requested (${versionTag})`, scoreNow, snapshot);
      showToast(`Recorded "Changes requested" (${versionTag})`);
    } else if (status === "rejected") {
      recordBriefVersion(`rejected (${versionTag})`, scoreNow, snapshot);
      showToast(`Recorded "Rejected" (${versionTag})`);
    }
  }

  function handleLockBriefAsApproved() {
    handleRecordApprovalDecision("approved", clientName || "Client", "Locked from Draft Brief view");
  }

  async function handleRunScopeCheck() {
    if (scopeCheckBusyRef.current) return;
    const trimmed = laterMessageText.trim();
    if (!trimmed) {
      setScopeCheckError("Paste a follow-up client message first.");
      return;
    }
    scopeCheckBusyRef.current = true;
    const baseline = lockedBrief
      ? applyApprovedScopeChanges(lockedBrief.brief, scopeChanges)
      : effectiveBrief;
    const baselineVer = lockedBrief ? lockedBrief.version : "current-draft";
    setScopeCheckLoading(true);
    setScopeCheckError(null);
    try {
      const res = await scopeCheckApi({
        confirmed_brief: baseline,
        new_message: trimmed,
        brief_version: baselineVer,
        reply_mode: scopeReplyMode,
        baseline_requirements: effectiveTraceability,
        use_llm: false,
      });
      setScopeCheckResult(res);
      const initialDecisions: Record<string, { decision: ScopeItemDecision; updatedAt: string }> = {};
      const nowIso = new Date().toISOString();
      for (const sc of res.items || []) {
        if (isActionableScopeChange(sc)) {
          initialDecisions[sc.id] = { decision: "pending", updatedAt: nowIso };
        }
      }
      const historyEntry: ScopeChangeHistoryEntry = {
        id: `sc-${Date.now()}`,
        checkedAt: nowIso,
        message: trimmed,
        baselineVersion: baselineVer,
        replyMode: scopeReplyMode,
        response: res,
        itemDecisions: initialDecisions,
        decisionLog: [],
      };
      setScopeChanges((prev) => [historyEntry, ...prev]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not check message.";
      setScopeCheckError(msg);
      showToast(msg);
    } finally {
      scopeCheckBusyRef.current = false;
      setScopeCheckLoading(false);
    }
  }

  function handleUpdateScopeItemDecision(
    historyEntryId: string,
    itemId: string,
    decision: ScopeItemDecision
  ) {
    const nowIso = new Date().toISOString();
    let changed = false;
    setScopeChanges((prev) =>
      prev.map((entry) => {
        if (entry.id !== historyEntryId) return entry;
        if (entry.itemDecisions?.[itemId]?.decision === decision) return entry;
        changed = true;
        const target = entry.response.items.find((it) => it.id === itemId);
        const nextDecisions = {
          ...(entry.itemDecisions ?? {}),
          [itemId]: { decision, updatedAt: nowIso },
        };
        const nextLog = [
          {
            itemId,
            fieldLabel: target?.field_label || "Scope item",
            changeLabel: target?.change_label || "Change",
            decision,
            timestamp: nowIso,
          },
          ...(entry.decisionLog ?? []),
        ].slice(0, 30);
        return {
          ...entry,
          itemDecisions: nextDecisions,
          decisionLog: nextLog,
        };
      })
    );
    if (changed) showToast(`Scope change marked ${decision}`);
  }

  useEffect(() => {
    if (!analysis || !scopeChanges.some((e) => (e.decisionLog?.length ?? 0) > 0)) return;
    recordBriefVersion(
      "working (scope decisions)",
      (effectiveReadiness ?? analysis.readiness).score,
      effectiveBrief
    );
    // Only record a working snapshot when scope decisions actually change
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scopeChanges]);

  function handleExportMarkdown() {
    if (!analysis) return;
    const snap: AnalyzeResponse = {
      ...analysis,
      brief: effectiveBrief,
      readiness: effectiveReadiness ?? analysis.readiness,
      checklist_confirmed: editableChecklist,
      questions: editableQuestions,
    };
    const verA = versions.find((v) => v.id === diffFromId) || versions[0];
    const verB = versions.find((v) => v.id === diffToId) || versions[versions.length - 1];
    const diffRows = verA && verB && verA.id !== verB.id ? computeVersionDiff(verA, verB) : [];
    const activeProj = projects.find((p) => p.id === activeProjectId);
    const md = formatBriefAsMarkdown(
      snap,
      versions,
      diffRows,
      verA && verB ? `${verA.label} -> ${verB.label}` : "",
      {
        projectTitle: activeProj?.name || "BriefReady Project",
        scopeChanges,
      }
    );
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "briefready-draft.md";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function dismissTour() {
    setTourOpen(false);
    safeStorageSetItem(TOUR_DONE_KEY, "1");
  }

  function dismissSingleNotice(key: string) {
    setDismissedNoticeKey(key);
    safeStorageSetItem(DISMISSED_NOTICE_KEY, key);
  }

  // Derived collections
  const visibleConflicts = analysis?.conflicts.filter((c) => !dismissedConflictIds.has(c.id)) ?? [];

  const filteredReviewItems = useMemo(() => {
    return (analysis?.review_items ?? []).filter((item) => {
      const eff = getEffectiveSemanticStatus(item);
      if (reviewFilter === "all") return true;
      if (reviewFilter === "red_flags") return false;
      if (reviewFilter === "needs_check") return eff === "needs_check";
      if (reviewFilter === "assumption") return eff === "assumption";
      if (reviewFilter === "unclear") return eff === "unclear";
      if (reviewFilter === "confirmed") return eff === "confirmed";
      if (reviewFilter === "superseded") return eff === "superseded";
      if (reviewFilter === "missing") return eff === "missing";
      if (reviewFilter === "changed") return Boolean(item.change_type && item.change_type !== "unchanged");
      return true;
    });
  }, [analysis, reviewFilter]);

  const needsCheckItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "needs_check");
  const assumptionItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "assumption");
  const unclearItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "unclear");
  const supersededItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "superseded");
  const resolvedByReplyItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "resolved_by_reply");
  const confirmedItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "confirmed");
  const contextItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "context");
  const missingItems = filteredReviewItems.filter((i) => getEffectiveSemanticStatus(i) === "missing");

  const confirmedSummaryLine = confirmedItems
    .slice(0, 4)
    .map((i) => i.quote || i.field_label)
    .join(", ");

  // Task 6 Question Cap: show at least top 5, never hide any High-impact item
  const highImpactCount = editableQuestions.filter((q) => q.priority === "high").length;
  const defaultCap = Math.max(5, highImpactCount);
  const visibleQuestions = showAllQuestions
    ? editableQuestions
    : editableQuestions.slice(0, defaultCap);
  const canToggleMore = editableQuestions.length > defaultCap;
  const remainingCount = Math.max(0, editableQuestions.length - defaultCap);
  const hiddenQuestionsCount = Math.max(0, editableQuestions.length - visibleQuestions.length);

  const effectiveBrief = useMemo(
    () => applyApprovedScopeChanges(editableBrief, scopeChanges),
    [editableBrief, scopeChanges]
  );

  const effectiveTraceability = useMemo(
    () => applyScopeChangesToTraceability(analysis?.traceability ?? [], scopeChanges),
    [analysis?.traceability, scopeChanges]
  );

  const pendingScopeCount = useMemo(
    () =>
      scopeChanges.reduce((acc, entry) => {
        const actionable = (entry.response.items || []).filter(isActionableScopeChange);
        return (
          acc +
          actionable.filter((it) => (entry.itemDecisions?.[it.id]?.decision ?? "pending") === "pending").length
        );
      }, 0),
    [scopeChanges]
  );

  const effectiveReadiness = useMemo(
    () => (analysis ? computeEffectiveReadiness(analysis.readiness, effectiveBrief) : null),
    [analysis, effectiveBrief]
  );

  const currentSnapshot: AnalyzeResponse | null = analysis && effectiveReadiness
    ? {
        ...analysis,
        brief: effectiveBrief,
        readiness: effectiveReadiness,
        checklist_confirmed: editableChecklist,
        questions: editableQuestions,
      }
    : null;

  const previewQuestionsText = currentSnapshot
    ? formatQuestionsAsText(
        currentSnapshot,
        questionTone,
        visibleQuestions,
        true,
        clientName,
        yourName
      )
    : "";

  // Single dismissible notice banner logic (max 1 simultaneous banner)
  const activeNotice = useMemo<{ key: string; tone: "warning" | "info"; text: string } | null>(() => {
    if (!analysis) {
      if (llmConfigured === false && dismissedNoticeKey !== "ai-not-configured") {
        return {
          key: "ai-not-configured",
          tone: "info",
          text: "AI is not set up on this server. Basic mode is used.",
        };
      }
      return null;
    }
    const isFallback =
      analysis.verification.analysis_mode === "hybrid_fallback" ||
      (analysis.verification.llm_attempted &&
        !analysis.verification.llm_succeeded &&
        analysis.verification.fallback_code !== "disabled");
    if (isFallback) {
      const code: FallbackCode = analysis.verification.fallback_code || "other";
      const key = `fallback-${code}`;
      if (dismissedNoticeKey !== key) {
        return {
          key,
          tone: "warning",
          text: formatAiFallbackNotice(code),
        };
      }
    }
    if (analysis.language_notice.confidence === "low" && analysis.language_notice.message) {
      const key = `lang-${analysis.language_notice.confidence}`;
      if (dismissedNoticeKey !== key) {
        return { key, tone: "warning", text: analysis.language_notice.message };
      }
    }
    if (
      analysis.verification.analysis_mode === "hybrid" &&
      analysis.verification.llm_succeeded &&
      analysis.verification.fallback_used &&
      analysis.verification.provider === "gemini"
    ) {
      const key = "provider-fallback-gemini";
      if (dismissedNoticeKey !== key) {
        return {
          key,
          tone: "info",
          text: "Primary AI (Groq) was unavailable — Gemini AI verified extraction was used.",
        };
      }
    }
    if (
      aiRefinedNotice &&
      analysis.verification.analysis_mode === "hybrid" &&
      analysis.verification.llm_succeeded
    ) {
      const key = `refined-${aiRefinedNotice}`;
      if (dismissedNoticeKey !== key) {
        return { key, tone: "info", text: aiRefinedNotice };
      }
    }
    if (llmConfigured === false && dismissedNoticeKey !== "ai-not-configured") {
      return {
        key: "ai-not-configured",
        tone: "info",
        text: "AI is not set up on this server. Basic mode (non-AI rules) is used.",
      };
    }
    return null;
  }, [analysis, aiRefinedNotice, dismissedNoticeKey, llmConfigured]);

  // 3-step workflow indicator: Analyse -> Clarify -> Track changes
  const step1Done = Boolean(analysis);
  const step2Done = hasCopiedQuestions;
  const step3Done = hasAddedReply || Boolean(analysis?.diff_summary) || scopeChanges.length > 0;

  const currentStepIdx = !analysis ? 1 : !hasCopiedQuestions ? 2 : 3;

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? projects[0];
  const activeProjectsCount = projects.filter((p) => !p.archived).length;

  const aiSucceeded =
    analysis?.verification.analysis_mode === "hybrid" &&
    analysis?.verification.llm_succeeded === true &&
    analysis?.verification.provider !== "basic";
  const resolvedAiProviderLabel = aiSucceeded
    ? analysis?.verification.provider === "groq"
      ? "Groq"
      : analysis?.verification.provider === "gemini"
        ? "Gemini"
        : (analysis?.verification.model_name || "").toLowerCase().includes("gemini")
          ? "Gemini"
          : (analysis?.verification.model_name || "").toLowerCase().includes("gpt-oss") ||
              (analysis?.verification.model_name || "").toLowerCase().includes("groq")
            ? "Groq"
            : "AI"
    : null;
  const aiFailed =
    analysis?.verification.analysis_mode === "hybrid_fallback" ||
    (analysis?.verification.llm_attempted === true &&
      analysis?.verification.llm_succeeded === false &&
      analysis?.verification.fallback_code !== "disabled");

  const aiModeLabel = aiSucceeded
    ? `AI extraction on (${resolvedAiProviderLabel})`
    : aiFailed
      ? "Basic mode: lower accuracy (AI unavailable)"
      : refiningWithAi
        ? "Basic mode: lower accuracy (checking AI…)"
        : llmConfigured === false
          ? "Basic mode: lower accuracy (no key)"
          : !useLlm || doNotSendToAi || analysis?.verification.analysis_mode === "rules_only"
            ? "Basic mode: lower accuracy"
            : "AI ready";

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to workspace
      </a>

      {/* Slim Single-Line Header */}
      <header className="top-header">
        <div className="brand-cluster">
          <h1 className="brand-title">
            <ShieldCheck size={20} color="var(--brand)" aria-hidden="true" />
            <span>BriefReady</span>
          </h1>
          <Button
            variant={viewMode === "dashboard" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setViewMode((v) => (v === "dashboard" ? "workspace" : "dashboard"))}
            title="Switch between Project Dashboard and Active Project Analysis"
          >
            <LayoutGrid size={14} aria-hidden="true" />
            <span>
              {viewMode === "dashboard"
                ? "Back to workspace"
                : `Dashboard (${activeProjectsCount})`}
            </span>
          </Button>
          {viewMode === "workspace" && activeProject && (
            <span title={`Active workspace: ${activeProject.name}`}>
              <Badge tone="brand">{activeProject.name}</Badge>
            </span>
          )}
          <Popover
            align="left"
            trigger={
              <>
                <Sparkles size={13} aria-hidden="true" />
                <span>{aiModeLabel}</span>
              </>
            }
          >
            <strong>{aiModeLabel}</strong>
            <p style={{ margin: "6px 0 0", color: "var(--text-secondary)" }}>
              Basic mode works offline without an API key. When AI extraction is on, only your
              pasted text is sent with emails and phone numbers masked. Nothing is stored on the server.
            </p>
          </Popover>
        </div>

        <div className="header-controls">
          <Popover
            trigger={
              <>
                <ShieldCheck size={14} aria-hidden="true" />
                <span>Privacy &amp; Data</span>
              </>
            }
          >
            <strong>Saved in this browser only</strong>
            <p style={{ margin: "6px 0", color: "var(--text-secondary)" }}>
              Saved in this browser only. Not synced across devices and can be cleared by your
              browser. Export a backup regularly from the Projects dashboard.
            </p>
            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
              <Button variant="secondary" size="sm" onClick={handleExportAllProjectsJson}>
                <Download size={14} aria-hidden="true" />
                <span>Export JSON backup</span>
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={handleClearAllData}
                title="Delete saved drafts, locked brief, and version history"
              >
                <Trash2 size={14} aria-hidden="true" />
                <span>Clear all data</span>
              </Button>
            </div>
          </Popover>

          <Popover
            trigger={
              <>
                <HelpCircle size={14} aria-hidden="true" />
                <span>Help</span>
              </>
            }
          >
            <strong>Legend &amp; shortcuts</strong>
            <ul style={{ margin: "6px 0", paddingLeft: "16px", color: "var(--text-secondary)" }}>
              <li>Solid green: Confirmed by client</li>
              <li>Dashed amber: Needs check (disagreement)</li>
              <li>Dotted yellow: Unclear phrasing</li>
              <li>Wavy red: Red-flag phrase</li>
              <li>Dotted red: Missing decision</li>
              <li>Shortcuts: Arrow keys switch tabs, Esc closes dialogs</li>
            </ul>
            <div style={{ display: "flex", gap: "6px", marginTop: "8px", flexWrap: "wrap" }}>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setTourStep(0);
                  setTourOpen(true);
                }}
              >
                Take the tour
              </Button>
            </div>
          </Popover>

          <ThemeToggle />
        </div>
      </header>

      {storageWarning && (
        <div
          className="notice-banner notice-warning no-print"
          role="alert"
          style={{ marginBottom: "12px" }}
        >
          <div style={{ display: "flex", gap: "8px", alignItems: "flex-start" }}>
            <AlertTriangle size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: "2px" }} />
            <span>{storageWarning}</span>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setStorageWarning(null)}>
            Dismiss
          </Button>
        </div>
      )}

      {viewMode === "dashboard" ? (
        <main id="main-content">
          <ProjectDashboard
            projects={projects}
            activeProjectId={activeProjectId}
            storageWarning={storageWarning}
            importError={importError}
            onSelectProject={handleSelectProject}
            onCreateProject={handleCreateProject}
            onRenameProject={handleRenameProject}
            onToggleArchive={handleToggleArchiveProject}
            onDeleteProject={handleDeleteProject}
            onExportAllJson={handleExportAllProjectsJson}
            onImportJsonFile={handleImportJsonFile}
          />
        </main>
      ) : (
        <>
      {/* Slim 3-Step Non-Blocking Step Bar */}
      <nav className="step-bar no-print" aria-label="Intake workflow steps">
        {[
          {
            num: 1,
            label: "Analyse",
            done: step1Done,
            onClick: () => {
              if (window.innerWidth < 960) setMobileSegment("input");
              requestTextareaRef.current?.focus();
              inputSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
            },
          },
          {
            num: 2,
            label: "Clarify",
            done: step2Done,
            onClick: () => {
              setActiveTab("questions");
              if (window.innerWidth < 960) setMobileSegment("questions");
              resultsTopRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
            },
          },
          {
            num: 3,
            label: "Track changes",
            done: step3Done,
            onClick: () => {
              if (analysis) {
                setActiveTab("scope");
                if (window.innerWidth < 960) setMobileSegment("scope");
                resultsTopRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
              } else {
                if (window.innerWidth < 960) setMobileSegment("input");
                replyTextareaRef.current?.focus();
                replyTextareaRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
              }
            },
          },
        ].map((st, idx) => (
          <span key={st.num} style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
            {idx > 0 && (
              <span className="step-sep" aria-hidden="true">
                →
              </span>
            )}
            <button
              type="button"
              className={`step-pill ${currentStepIdx === st.num ? "is-current" : ""} ${st.done ? "is-done" : ""}`.trim()}
              onClick={st.onClick}
            >
              {st.done ? <Check size={13} aria-hidden="true" /> : <span>{st.num}.</span>}
              <span>{st.label}</span>
            </button>
          </span>
        ))}
      </nav>

      {/* Single Dismissible Top Notice Banner */}
      {activeNotice && (
        <div className={`notice-banner notice-${activeNotice.tone}`} role="status">
          <div style={{ display: "flex", gap: "8px", alignItems: "flex-start" }}>
            {activeNotice.tone === "warning" ? (
              <AlertTriangle size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: "2px" }} />
            ) : (
              <Info size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: "2px" }} />
            )}
            <span>{activeNotice.text}</span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            aria-label="Dismiss notice"
            onClick={() => dismissSingleNotice(activeNotice.key)}
          >
            Dismiss
          </Button>
        </div>
      )}

      {/* Mobile Segmented Navigation */}
      <div className="mobile-segment-bar no-print" role="navigation" aria-label="Mobile sections">
        {(
          [
            ["input", "Input"],
            ["questions", "Questions"],
            ["review", "Review"],
            ["traceability", "Traceability"],
            ["brief", "Brief"],
            ["risk", "Risk"],
            ["approval", "Approval"],
            ["versions", "Versions"],
            ["scope", "Scope"],
            ["checklist", "Checklist"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`mobile-seg-btn ${mobileSegment === id ? "is-active" : ""}`}
            aria-pressed={mobileSegment === id}
            onClick={() => {
              setMobileSegment(id);
              if (id !== "input") {
                setActiveTab(id);
              }
            }}
          >
            {label}
          </button>
        ))}
      </div>

      <main id="main-content" className="workspace-grid">
        {/* LEFT COLUMN (Sticky on Desktop, Input segment on Mobile) */}
        <section
          ref={inputSectionRef}
          aria-label="Client message and reply"
          className={`sticky-left-col no-print ${mobileSegment !== "input" ? "mobile-hidden-pane" : ""}`}
        >
          <Card>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "8px", flexWrap: "wrap" }}>
              <label htmlFor={requestInputId} style={{ fontWeight: 700, fontSize: "var(--fs-16)" }}>
                Paste client request
              </label>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <Popover
                  align="right"
                  trigger={<span>Samples (6)</span>}
                >
                  <strong>Try a one-click sample</strong>
                  <div style={{ display: "flex", flexDirection: "column", gap: "4px", marginTop: "6px" }}>
                    {SAMPLE_PRESETS.map((preset) => (
                      <Button
                        key={preset.id}
                        variant="ghost"
                        size="sm"
                        style={{ justifyContent: "flex-start", textAlign: "left" }}
                        onClick={() => void handleLoadPreset(preset.id)}
                      >
                        {preset.label}
                      </Button>
                    ))}
                  </div>
                </Popover>
                <span style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                  {requestText.length.toLocaleString()} / {maxRequestLen.toLocaleString()}
                </span>
              </div>
            </div>
            <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
              Turn client messages into verified briefs, risk checks, and tracked scope changes.
            </p>
            {!analysis && !requestText.trim() && (
              <div className="mobile-only-samples" style={{ marginTop: "8px" }}>
                <div style={{ fontSize: "var(--fs-12)", fontWeight: 700, color: "var(--text-secondary)", marginBottom: "6px" }}>
                  Try a sample message:
                </div>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                  {SAMPLE_PRESETS.map((preset) => (
                    <Button
                      key={preset.id}
                      variant="secondary"
                      size="sm"
                      onClick={() => void handleLoadPreset(preset.id)}
                    >
                      {preset.label}
                    </Button>
                  ))}
                </div>
              </div>
            )}

            <textarea
              ref={requestTextareaRef}
              id={requestInputId}
              rows={5}
              maxLength={maxRequestLen}
              className="ui-textarea"
              style={{ marginTop: "8px" }}
              placeholder="Paste the client's email, chat message, or project notes here..."
              value={requestText}
              onChange={(e) => setRequestText(e.target.value)}
            />

            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "8px",
                marginTop: "10px",
              }}
            >
              <Button
                variant="primary"
                size="md"
                loading={loading}
                onClick={() =>
                  void runAnalysis({
                    isReplyUpdate: false,
                    forceRebuildOutputs: !hasCompletedFirstAnalysis,
                  })
                }
              >
                <RefreshCw size={15} aria-hidden="true" />
                <span>{loading ? "Checking…" : "Analyse message"}</span>
              </Button>

              <label
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "6px",
                  fontSize: "var(--fs-12)",
                  color: llmConfigured === false ? "var(--text-muted)" : "var(--text-secondary)",
                  cursor: llmConfigured === false ? "not-allowed" : "pointer",
                }}
                title={llmConfigured === false ? "AI is not set up on this server. Basic mode is used." : undefined}
              >
                <input
                  type="checkbox"
                  disabled={llmConfigured === false}
                  checked={doNotSendToAi || !useLlm || llmConfigured === false}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setDoNotSendToAi(checked);
                    setUseLlm(!checked);
                  }}
                />
                <span>Do not send to AI</span>
              </label>
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: "6px",
                marginTop: "8px",
                fontSize: "var(--fs-12)",
                color: "var(--text-muted)",
              }}
            >
              <span>
                {draftSavedAt
                  ? `Draft saved in this browser only (${draftSavedAt})`
                  : "Nothing saved yet — stays in browser"}
              </span>
              {refiningWithAi && (
                <span style={{ color: "var(--brand)", fontWeight: 600 }}>
                  AI is checking extra details…
                </span>
              )}
            </div>

            {errorInfo && (
              <div className="notice-banner notice-danger" role="alert" style={{ marginTop: "10px" }}>
                <div>
                  <strong>{errorInfo.title}</strong>
                  <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)" }}>
                    {errorInfo.body}
                    {rateCountdown > 0 ? ` Retry available in ${rateCountdown}s.` : ""}
                  </p>
                  <div style={{ display: "flex", gap: "8px", marginTop: "8px", flexWrap: "wrap" }}>
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={rateCountdown > 0}
                      onClick={() => void runAnalysis()}
                    >
                      Retry
                    </Button>
                    <CopyButton
                      variant="ghost"
                      size="sm"
                      label="Copy error code"
                      getText={() => errorInfo.code}
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Highlighted Original Wording */}
            {analysis && (
              <div style={{ marginTop: "12px", paddingTop: "12px", borderTop: "1px solid var(--border-subtle)" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
                  <button
                    type="button"
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    aria-expanded={sourceExpanded}
                    onClick={() => setSourceExpanded((p) => !p)}
                  >
                    {sourceExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    <span>Client wording with highlights</span>
                  </button>
                  <button
                    type="button"
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    aria-expanded={legendExpanded}
                    onClick={() => setLegendExpanded((p) => !p)}
                  >
                    <span>Legend</span>
                  </button>
                </div>

                {legendExpanded && (
                  <div
                    style={{
                      display: "flex",
                      flexWrap: "wrap",
                      gap: "6px",
                      marginTop: "6px",
                      fontSize: "var(--fs-12)",
                    }}
                  >
                    <StatusBadge status="confirmed" />
                    <StatusBadge status="assumption" />
                    <StatusBadge status="needs_check" />
                    <StatusBadge status="unclear" />
                    <StatusBadge status="red_flag" />
                    <StatusBadge status="context" />
                    <StatusBadge status="superseded" />
                  </div>
                )}

                {sourceExpanded && (
                  <div style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "10px" }}>
                    <div>
                      <span className="origin-tag-pill" style={{ marginBottom: "4px" }}>Request</span>
                      <HighlightedText
                        text={analysis.normalized_request}
                        source="request"
                        items={analysis.review_items}
                        redFlags={analysis.red_flags}
                        spamSignals={analysis.spam_report?.signals}
                        activeItemId={activeItemId}
                        hoveredItemId={hoveredItemId}
                        flashedItemId={flashedItemId}
                        onSelectItem={handleJumpToReviewCard}
                        onHoverItem={setHoveredItemId}
                      />
                    </div>
                    {(analysis.normalized_replies.length > 0
                      ? analysis.normalized_replies.map((txt, idx) => ({
                          txt,
                          src: (`reply_${idx + 1}` as "reply_1" | "reply_2" | "reply_3"),
                          label: `Reply ${idx + 1}`,
                        }))
                      : analysis.normalized_reply
                        ? [{ txt: analysis.normalized_reply, src: "reply" as const, label: "Reply 1" }]
                        : []
                    ).map((rep) => (
                      <div key={rep.src} style={{ paddingTop: "8px", borderTop: "1px dashed var(--border-subtle)" }}>
                        <span className="origin-tag-pill" style={{ marginBottom: "4px" }}>{rep.label}</span>
                        <HighlightedText
                          text={rep.txt}
                          source={rep.src}
                          items={analysis.review_items}
                          redFlags={analysis.red_flags}
                          spamSignals={analysis.spam_report?.signals}
                          activeItemId={activeItemId}
                          hoveredItemId={hoveredItemId}
                          flashedItemId={flashedItemId}
                          onSelectItem={handleJumpToReviewCard}
                          onHoverItem={setHoveredItemId}
                        />
                      </div>
                    ))}
                  </div>
                )}
                <span className="visually-hidden" role="status" aria-live="polite">
                  {analysisAnnouncement}
                </span>
              </div>
            )}
          </Card>

          {/* Guided Follow-Up Client Reply Box */}
          <Card>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
              <label htmlFor={replyInputId} style={{ fontWeight: 700, fontSize: "var(--fs-14)" }}>
                Client&apos;s answer (paste email or chat)
              </label>
              <div style={{ display: "flex", gap: "4px" }}>
                {replies.length < 3 && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setReplies((prev) => [...prev, ""])}
                  >
                    + Add reply
                  </Button>
                )}
                <Button variant="ghost" size="sm" onClick={handleFillSampleReply}>
                  Sample reply
                </Button>
              </div>
            </div>

            {replies.map((rep, idx) => (
              <div key={idx} className="reply-box" style={{ marginTop: "8px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
                  <span style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)", fontWeight: 600 }}>
                    Reply {idx + 1} of 3
                  </span>
                  {(rep.trim() || replies.length > 1) && (
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Remove reply ${idx + 1}`}
                      onClick={() => {
                        const prevReplies = [...replies];
                        const nextReplies =
                          prevReplies.length > 1
                            ? prevReplies.filter((_, i) => i !== idx)
                            : [""];
                        setReplies(nextReplies);
                        showToast(`Removed Reply ${idx + 1}`, () => {
                          setReplies(prevReplies);
                        });
                      }}
                    >
                      Remove
                    </Button>
                  )}
                </div>
                <textarea
                  ref={idx === 0 ? replyTextareaRef : undefined}
                  id={idx === 0 ? replyInputId : `${replyInputId}-${idx}`}
                  rows={2}
                  maxLength={maxReplyLen}
                  className="ui-textarea"
                  aria-label={`Client answer Reply ${idx + 1} of 3`}
                  placeholder="Paste what the client answered here..."
                  value={rep}
                  onChange={(e) => {
                    const val = e.target.value;
                    setReplies((prev) => prev.map((r, i) => (i === idx ? val : r)));
                  }}
                />
              </div>
            ))}

            <div style={{ marginTop: "10px", display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
              <Button
                variant="secondary"
                size="sm"
                loading={loading}
                disabled={!requestText.trim() || !replies.some((r) => r.trim())}
                onClick={() =>
                  void runAnalysis({
                    isReplyUpdate: true,
                    forceRebuildOutputs: true,
                  })
                }
              >
                <span>Update brief from reply</span>
              </Button>
              <span className="visually-hidden" role="status" aria-live="polite">
                {replyAnnouncement}
              </span>
            </div>
          </Card>
        </section>

        {/* RIGHT COLUMN (Results) */}
        <section
          ref={resultsTopRef}
          aria-label="Analysis results"
          className={`results-col no-print ${mobileSegment === "input" ? "mobile-hidden-pane" : ""}`}
        >
          {!analysis ? (
            loading ? (
              <Card>
                <Skeleton />
              </Card>
            ) : (
              <EmptyState
                icon={<FileText size={28} />}
                heading="Paste a client message to see what is missing"
                description={
                  requestText.trim()
                    ? "Click Analyse message when you are ready to check this request."
                    : "Every point is checked against your client's words. Try one of these examples to see how it works:"
                }
              >
                {!requestText.trim() && (
                  <div className="example-grid">
                    {SAMPLE_PRESETS.map((preset) => (
                      <button
                        key={preset.id}
                        type="button"
                        className="example-card-btn"
                        onClick={() => handleLoadPreset(preset.id)}
                      >
                        <strong style={{ fontSize: "var(--fs-14)", color: "var(--text-primary)" }}>
                          {preset.label}
                        </strong>
                        {preset.description && (
                          <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                            {preset.description}
                          </span>
                        )}
                      </button>
                    ))}
                  </div>
                )}
              </EmptyState>
            )
          ) : (
            <Card>
              {/* Outcome Header (Meaning First, Score Second) */}
              <div className="outcome-header">
                <div>
                  <h2 className="outcome-headline">
                    {editableQuestions.length > 0
                      ? `${editableQuestions.length} question${editableQuestions.length === 1 ? "" : "s"} to clarify before quoting`
                      : "All core project details are confirmed"}
                  </h2>
                  <p className="outcome-sub">
                    Every point is checked against your client&apos;s words ·{" "}
                    {effectiveReadiness?.grade_label ?? analysis.readiness.grade_label}
                  </p>
                </div>

                {/* Bordered Self-Contained Project Readiness Card */}
                <div className="readiness-card">
                  <div className="score-pill" title={analysis.readiness.formula_summary}>
                    <span style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                      Project Readiness
                    </span>
                    <strong>
                      {(effectiveReadiness ?? analysis.readiness).score} / {analysis.readiness.max_score}
                    </strong>
                    {(effectiveReadiness?.delta_summary ?? analysis.readiness.delta_summary) && (
                      <Badge tone="brand">
                        {effectiveReadiness?.delta_summary ?? analysis.readiness.delta_summary}
                      </Badge>
                    )}
                  </div>
                  <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                    Decision-support indicator, not a guarantee that a project is safe to accept.
                  </p>

                  <div
                    className="readiness-bar-track"
                    role="progressbar"
                    aria-valuenow={(effectiveReadiness ?? analysis.readiness).score}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label="Project Readiness score"
                    style={{ marginTop: "8px" }}
                  >
                    <div
                      className="readiness-bar-fill"
                      style={{ width: `${(effectiveReadiness ?? analysis.readiness).score}%` }}
                    />
                  </div>

                  <Disclosure
                    summary={
                      <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)", cursor: "pointer" }}>
                        How Project Readiness is calculated ({analysis.readiness.penalties.join(", ") || "no penalties"})
                      </span>
                    }
                  >
                    <div
                      style={{
                        marginTop: "6px",
                        display: "grid",
                        gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
                        gap: "4px 12px",
                        fontSize: "var(--fs-12)",
                      }}
                    >
                      {(effectiveReadiness ?? analysis.readiness).breakdown.map((b) => (
                        <div key={b.field} style={{ display: "flex", justifyContent: "space-between", gap: "6px" }}>
                          <span>{b.label}</span>
                          <strong>
                            {b.weight > 0 ? `${b.earned}/${b.weight}` : `${b.earned > 0 ? "+" : ""}${b.earned} pts`}
                          </strong>
                        </div>
                      ))}
                      {typeof analysis.readiness.score_delta === "number" && analysis.readiness.score_delta > 0 && (
                        <div style={{ display: "flex", justifyContent: "space-between", gap: "6px", color: "var(--confirmed-text)" }}>
                          <span>{analysis.readiness.delta_reasons?.join(", ") || "Reply gain"}</span>
                          <strong>+{analysis.readiness.score_delta} pts</strong>
                        </div>
                      )}
                    </div>
                    {analysis.readiness.quality_categories && analysis.readiness.quality_categories.length > 0 && (
                      <div style={{ marginTop: "10px", paddingTop: "8px", borderTop: "1px solid var(--border-subtle)" }}>
                        <div style={{ fontSize: "var(--fs-12)", fontWeight: 700, marginBottom: "6px" }}>
                          Weighted Quality Rubric (100 pts, evidence-backed only)
                        </div>
                        <div style={{ display: "grid", gap: "6px" }}>
                          {analysis.readiness.quality_categories.map((cat) => (
                            <div key={cat.category} style={{ fontSize: "var(--fs-12)" }}>
                              <div style={{ display: "flex", justifyContent: "space-between", gap: "8px" }}>
                                <span>{cat.label} (weight {cat.weight})</span>
                                <strong>{cat.earned} / {cat.weight}</strong>
                              </div>
                              {cat.missing_items.length > 0 && (
                                <div style={{ color: "var(--missing-text)" }}>
                                  Missing: {cat.missing_items.join(", ")}
                                </div>
                              )}
                              {cat.unclear_items.length > 0 && (
                                <div style={{ color: "var(--unclear-text)" }}>
                                  Unclear: {cat.unclear_items.join(", ")}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                        {analysis.readiness.suggestions && analysis.readiness.suggestions.length > 0 && (
                          <ul style={{ margin: "6px 0 0", paddingLeft: "16px", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                            {analysis.readiness.suggestions.slice(0, 3).map((sug, i) => (
                              <li key={i}>{sug}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}
                  </Disclosure>
                </div>
              </div>

              {/* Single Guided Next-Step Bar */}
              <div className="next-step-bar" style={{ marginTop: "12px" }} role="status">
                {!hasCopiedQuestions && editableQuestions.length > 0 ? (
                  <>
                    <span className="next-step-text">
                      Next step: {visibleQuestions.length} question{visibleQuestions.length === 1 ? "" : "s"} ready to clarify before quoting.
                    </span>
                    <CopyButton
                      variant="primary"
                      size="sm"
                      className="desktop-primary-copy"
                      label="Copy questions to send"
                      getText={() => previewQuestionsText}
                      onCopied={() => {
                        setHasCopiedQuestions(true);
                        showToast(
                          `${visibleQuestions.length} question${visibleQuestions.length === 1 ? "" : "s"} copied`
                        );
                      }}
                    />
                  </>
                ) : (
                  <>
                    <span className="next-step-text">
                      {hasCopiedQuestions
                        ? "Copied. When your client replies, paste it here."
                        : "Brief ready. Lock as approved or paste a follow-up reply."}
                    </span>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        if (window.innerWidth < 960) setMobileSegment("input");
                        replyTextareaRef.current?.focus();
                        replyTextareaRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
                      }}
                    >
                      Paste reply
                    </Button>
                  </>
                )}
              </div>

              {/* Spam & Scam Safety Check Banner */}
              {analysis.spam_report && analysis.spam_report.risk_level !== "none" && (
                <div
                  className={`notice-banner ${analysis.spam_report.risk_level === "high" ? "notice-danger" : "notice-warning"}`}
                  style={{ marginTop: "12px", flexDirection: "column", alignItems: "flex-start" }}
                  role="alert"
                >
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                    <AlertTriangle size={16} aria-hidden="true" />
                    <strong>{analysis.spam_report.summary}</strong>
                    <span className={`severity-pill severity-${analysis.spam_report.risk_level === "high" ? "serious" : "warning"}`}>
                      {analysis.spam_report.risk_level === "high" ? "High spam/scam risk" : "Spam caution"} ({analysis.spam_report.score}/100)
                    </span>
                  </div>
                  <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "6px" }}>
                    {analysis.spam_report.signals.map((sp) => (
                      <button
                        key={`${sp.rule_id}-${sp.quote_span.start}`}
                        type="button"
                        className="review-quote-btn"
                        style={{ fontSize: "var(--fs-12)" }}
                        onClick={() => handleJumpToReviewCard(`sp-${sp.quote_span.start}`)}
                      >
                        “{sp.quote}” ({sp.category.replace("_", " ")})
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Reply Summary + Diff Table if Reply Applied */}
              {analysis.diff_summary && (
                <div className="notice-banner notice-info" style={{ marginTop: "12px", flexDirection: "column" }} role="status">
                  <div style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 700 }}>
                    <GitCompare size={15} aria-hidden="true" />
                    <span>{analysis.reply_summary?.summary_text || analysis.diff_summary}</span>
                  </div>
                  {analysis.reply_diff.length > 0 && (
                    <div className="diff-table-wrap" style={{ width: "100%" }}>
                      <table className="diff-table">
                        <thead>
                          <tr>
                            <th scope="col">Field</th>
                            <th scope="col">Before</th>
                            <th scope="col">After</th>
                            <th scope="col">Origin &amp; Quote</th>
                          </tr>
                        </thead>
                        <tbody>
                          {analysis.reply_diff.map((row) => (
                            <tr key={row.field} className={row.changed ? "diff-row-changed" : ""}>
                              <td>{row.field_label}</td>
                              <td>{row.previous_status}</td>
                              <td>
                                <strong>{row.new_status}</strong>
                              </td>
                              <td>
                                {row.previous_quote && row.quote && row.previous_quote !== row.quote
                                  ? `Changed in reply: “${row.previous_quote}” → “${row.quote}”`
                                  : row.quote
                                    ? `${formatOriginLabel(row.source)}: “${row.quote}”`
                                    : "—"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {/* Desktop Output Tabs */}
              <div style={{ marginTop: "14px" }}>
                <Tabs
                  ariaLabel="Result views"
                  activeId={activeTab}
                  onChange={(id) => {
                    const nextTab = id as TabId;
                    setActiveTab(nextTab);
                  }}
                  tabs={[
                    { id: "questions", label: "Questions", count: editableQuestions.length },
                    { id: "review", label: "Review", count: analysis.review_items.length + analysis.red_flags.length },
                    { id: "traceability", label: "Traceability", count: effectiveTraceability.length },
                    { id: "brief", label: "Brief" },
                    { id: "risk", label: "Risk", count: analysis.risk_report?.items.length ?? 0 },
                    { id: "approval", label: "Approval" },
                    { id: "versions", label: "Versions", count: versions.length },
                    {
                      id: "scope",
                      label: "Scope",
                      count:
                        pendingScopeCount > 0
                          ? pendingScopeCount
                          : scopeChanges.reduce(
                              (acc, e) => acc + (e.response.items || []).filter(isActionableScopeChange).length,
                              0
                            ) || scopeChanges.length,
                    },
                    {
                      id: "checklist",
                      label: "Checklist",
                      count: editableChecklist.length + analysis.checklist_to_confirm.length,
                    },
                  ]}
                />

                {/* TAB: QUESTIONS */}
                <div role="tabpanel" aria-labelledby="tab-questions" hidden={activeTab !== "questions"}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "10px" }}>
                    <div style={{ fontSize: "var(--fs-14)", fontWeight: 600, color: "var(--text-secondary)" }}>
                      {analysis.normalized_replies.length > 0
                        ? `${analysis.resolved_questions.length} answered, ${editableQuestions.length} still open`
                        : `${editableQuestions.length} clarification question${editableQuestions.length === 1 ? "" : "s"}`}
                    </div>
                    {editableQuestions.length > 0 && (
                      <div style={{ display: "flex", gap: "4px" }} role="group" aria-label="Question grouping">
                        <Button
                          variant={questionViewMode === "ranked" ? "primary" : "secondary"}
                          size="sm"
                          onClick={() => setQuestionViewMode("ranked")}
                        >
                          Ranked priority
                        </Button>
                        <Button
                          variant={questionViewMode === "grouped" ? "primary" : "secondary"}
                          size="sm"
                          onClick={() => setQuestionViewMode("grouped")}
                        >
                          Grouped by category
                        </Button>
                      </div>
                    )}
                  </div>
                  {editableQuestions.length === 0 ? (
                    <EmptyState
                      icon={<Check size={24} />}
                      heading="No open questions left"
                      description="Everything core has been confirmed. Review the Draft Brief or record client approval."
                    />
                  ) : (
                    <>
                      {questionViewMode === "grouped" ? (
                        <div style={{ display: "grid", gap: "12px" }}>
                          {QUESTION_CATEGORY_ORDER.map((catKey) => {
                            const catItems = editableQuestions.filter(
                              (item) => (item.category_group || "optional") === catKey
                            );
                            if (catItems.length === 0) return null;
                            return (
                              <section key={catKey} className="checklist-section">
                                <h3 style={{ margin: "0 0 8px", fontSize: "var(--fs-14)" }}>
                                  {QUESTION_CATEGORY_TITLES[catKey]} ({catItems.length})
                                </h3>
                                <ol className="question-list">
                                  {catItems.map((q) => (
                                    <li key={q.id} className="question-card">
                                      <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", flexWrap: "wrap" }}>
                                        <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", alignItems: "center" }}>
                                          <Badge tone="brand">{q.priority} impact</Badge>
                                          <Badge>{q.related_requirement || q.field_label}</Badge>
                                        </div>
                                        <CopyButton
                                          size="sm"
                                          variant="ghost"
                                          label="Copy"
                                          getText={() => q.question}
                                          onCopied={() => showToast("Question copied")}
                                        />
                                      </div>
                                      <p className="question-prose">{q.question}</p>
                                      <p className="question-why">
                                        <strong>Why we ask:</strong> {q.reason}
                                        {q.potential_impact ? ` · Potential impact: ${q.potential_impact}` : ""}
                                      </p>
                                    </li>
                                  ))}
                                </ol>
                              </section>
                            );
                          })}
                        </div>
                      ) : (
                      <ol className="question-list">
                        {visibleQuestions.map((q, idx) => {
                          const isEditingQ = editingQuestionId === q.id;
                          return (
                            <li id={`question-card-${q.id}`} tabIndex={-1} key={q.id} className="question-card">
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                                  <Badge tone="brand">#{idx + 1}</Badge>
                                  <span
                                    className="ui-badge"
                                    title="Order: disagreements first, then missing scope/deadline/content owner, then medium/low."
                                  >
                                    {q.priority === "high" ? (
                                      <AlertTriangle size={12} color="var(--needs-check-icon)" aria-hidden="true" />
                                    ) : (
                                      <HelpCircle size={12} aria-hidden="true" />
                                    )}
                                    <span>{q.priority} impact</span>
                                  </span>
                                  {q.category_label && <Badge>{q.category_label}</Badge>}
                                  <Badge>{q.related_requirement || q.field_label}</Badge>
                                </div>

                                <div style={{ display: "flex", gap: "4px", alignItems: "center", flexWrap: "wrap" }}>
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() =>
                                      setAnsweringQuestionId(answeringQuestionId === q.id ? null : q.id)
                                    }
                                  >
                                    Add the client&apos;s answer
                                  </Button>
                                  {!isEditingQ && (
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => setEditingQuestionId(q.id)}
                                    >
                                      <Edit3 size={13} aria-hidden="true" />
                                      <span>Edit</span>
                                    </Button>
                                  )}
                                  <Popover
                                    trigger={
                                      <>
                                        <MoreHorizontal size={14} aria-hidden="true" />
                                        <span className="visually-hidden">More question actions</span>
                                      </>
                                    }
                                  >
                                    <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                                      <CopyButton
                                        size="sm"
                                        variant="secondary"
                                        label="Copy this question"
                                        getText={() => q.question}
                                        onCopied={() => showToast(`Copied question #${idx + 1}`)}
                                      />
                                      <Button
                                        variant="danger"
                                        size="sm"
                                        onClick={() => {
                                          const prev = editableQuestions;
                                          setQuestionsEdited(true);
                                          setEditableQuestions((cur) =>
                                            cur.filter((item) => item.id !== q.id).map((it, n) => ({ ...it, rank: n + 1 }))
                                          );
                                          showToast("Question removed", () => {
                                            setEditableQuestions(prev);
                                          });
                                        }}
                                      >
                                        Remove question
                                      </Button>
                                    </div>
                                  </Popover>
                                </div>
                              </div>

                              {isEditingQ ? (
                                <div style={{ marginTop: "8px" }}>
                                  <QuestionEditor
                                    initialText={q.question}
                                    onSave={(nextText) => {
                                      setQuestionsEdited(true);
                                      setEditableQuestions((prev) =>
                                        prev.map((item) =>
                                          item.id === q.id ? { ...item, question: nextText } : item
                                        )
                                      );
                                      setEditingQuestionId(null);
                                    }}
                                    onCancel={() => setEditingQuestionId(null)}
                                  />
                                </div>
                              ) : (
                                <p className="question-prose">{q.question}</p>
                              )}

                              <p className="question-why">
                                <strong>Why we ask:</strong> {q.reason}
                                {q.potential_impact && (
                                  <>
                                    {" "}· <strong>If unanswered:</strong> {q.potential_impact}
                                  </>
                                )}
                                {q.basis_quote && (() => {
                                  const linkedItem = analysis.review_items.find(
                                    (it) =>
                                      it.field === q.field &&
                                      it.quote &&
                                      q.basis_quote!.toLowerCase().includes(it.quote.toLowerCase())
                                  );
                                  return linkedItem ? (
                                    <>
                                      {" "}·{" "}
                                      <button
                                        type="button"
                                        className="review-quote-btn"
                                        style={{ fontSize: "var(--fs-12)" }}
                                        onClick={() => handleJumpToHighlight(linkedItem.id)}
                                      >
                                        quote: “{q.basis_quote}”
                                      </button>
                                    </>
                                  ) : (
                                    <> · quote: “{q.basis_quote}”</>
                                  );
                                })()}
                              </p>

                              {answeringQuestionId === q.id && (
                                <QuestionAnswerInput
                                  fieldLabel={q.field_label}
                                  onSubmit={(ans) => void handleSubmitQuestionAnswer(ans)}
                                  onCancel={() => setAnsweringQuestionId(null)}
                                />
                              )}
                            </li>
                          );
                        })}
                      </ol>
                      )}

                      {questionViewMode === "ranked" && canToggleMore && (
                        <div style={{ marginTop: "10px" }}>
                          <Button
                            variant="secondary"
                            size="sm"
                            aria-expanded={showAllQuestions}
                            onClick={() => setShowAllQuestions((s) => !s)}
                          >
                            {showAllQuestions
                              ? "Show fewer"
                              : `Show ${remainingCount} more`}
                          </Button>
                        </div>
                      )}

                      {/* Live Sendable Message Preview (Browser-only optional names + 3 fixed formats) */}
                      <div className="message-preview-box">
                        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginBottom: "8px" }}>
                          <label style={{ display: "flex", alignItems: "center", gap: "4px", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                            <span>Client name:</span>
                            <input
                              type="text"
                              className="ui-input"
                              style={{ width: "130px", minHeight: "30px", padding: "3px 8px", fontSize: "var(--fs-12)" }}
                              placeholder="Optional"
                              value={clientName}
                              onChange={(e) => setClientName(e.target.value)}
                            />
                          </label>
                          <label style={{ display: "flex", alignItems: "center", gap: "4px", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                            <span>Your name:</span>
                            <input
                              type="text"
                              className="ui-input"
                              style={{ width: "130px", minHeight: "30px", padding: "3px 8px", fontSize: "var(--fs-12)" }}
                              placeholder="Optional"
                              value={yourName}
                              onChange={(e) => setYourName(e.target.value)}
                            />
                          </label>
                        </div>
                        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
                          <div style={{ display: "flex", gap: "6px", alignItems: "center", flexWrap: "wrap" }}>
                            <strong style={{ fontSize: "var(--fs-14)" }}>Message preview</strong>
                            <span style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                              ({previewQuestionsText.length} chars)
                            </span>
                            <Chip
                              active={questionTone === "formal_email"}
                              onClick={() => setQuestionTone("formal_email")}
                            >
                              Formal email
                            </Chip>
                            <Chip
                              active={questionTone === "short_chat"}
                              onClick={() => setQuestionTone("short_chat")}
                            >
                              Short chat message
                            </Chip>
                            <Chip
                              active={questionTone === "numbered_list"}
                              onClick={() => setQuestionTone("numbered_list")}
                            >
                              Numbered list
                            </Chip>
                          </div>

                          <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                            <CopyButton
                              variant="secondary"
                              size="sm"
                              label="Copy message preview"
                              getText={() => previewQuestionsText}
                              onCopied={() => {
                                setHasCopiedQuestions(true);
                                showToast(
                                  `${visibleQuestions.length} question${visibleQuestions.length === 1 ? "" : "s"} copied`
                                );
                              }}
                            />
                            {hiddenQuestionsCount > 0 && (
                              <CopyButton
                                variant="secondary"
                                size="sm"
                                label={`Copy all (${editableQuestions.length})`}
                                getText={() =>
                                  currentSnapshot
                                    ? formatQuestionsAsText(
                                        currentSnapshot,
                                        questionTone,
                                        editableQuestions,
                                        true,
                                        clientName,
                                        yourName
                                      )
                                    : ""
                                }
                                onCopied={() => {
                                  setHasCopiedQuestions(true);
                                  showToast(`All ${editableQuestions.length} questions copied`);
                                }}
                              />
                            )}
                          </div>
                        </div>
                        <pre className="message-preview-pre">{previewQuestionsText}</pre>
                      </div>
                    </>
                  )}
                </div>

                {/* TAB: REVIEW */}
                <div role="tabpanel" aria-labelledby="tab-review" hidden={activeTab !== "review"}>
                  <details
                    className="evidence-details"
                    open={typeof window !== "undefined" ? window.innerWidth >= 960 : true}
                  >
                      <summary>
                        Evidence &amp; verification: {analysis.review_items.filter((i) => i.status !== "missing" && i.status !== "assumption" && i.quote_verified !== false).length} verified quotes ·{" "}
                        {analysis.verification.llm_dropped_unverified} quote not verified (downgraded)
                      </summary>
                      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: "8px", marginTop: "6px" }}>
                        <span>
                          Verified quotes:{" "}
                          <strong>{analysis.review_items.filter((i) => i.status !== "missing" && i.status !== "assumption" && i.quote_verified !== false).length}</strong> ·{" "}
                          {analysis.verification.llm_dropped_unverified} downgraded (quote not verified) ·{" "}
                          <strong>
                            {aiSucceeded ? `AI-assisted (${resolvedAiProviderLabel}) + rules` : "Basic mode: lower accuracy"}
                          </strong>
                        </span>
                      {analysis.evidence && (
                        <span>
                          Rules {analysis.evidence.rules_only}, AI {analysis.evidence.model_only}, Both{" "}
                          {analysis.evidence.both}, {analysis.evidence.latency_ms} ms
                        </span>
                      )}
                    </div>
                  </details>

                  {(() => {
                    const needsCheckCount =
                      analysis.review_items.filter((i) => getEffectiveSemanticStatus(i) === "needs_check").length +
                      (visibleConflicts.length > 0 &&
                      analysis.review_items.filter((i) => getEffectiveSemanticStatus(i) === "needs_check").length === 0
                        ? visibleConflicts.length
                        : 0);
                    return (
                      <div className="filter-row" role="group" aria-label="Filter review points">
                        {(
                          [
                            ["all", "All"],
                            ["red_flags", `Red flags (${analysis.red_flags.length})`],
                            ["needs_check", `Needs check (${needsCheckCount})`],
                            ["assumption", `Assumptions (${analysis.review_items.filter((i) => getEffectiveSemanticStatus(i) === "assumption").length})`],
                            ["unclear", `Unclear (${analysis.review_items.filter((i) => getEffectiveSemanticStatus(i) === "unclear").length})`],
                            ["confirmed", `Confirmed (${analysis.review_items.filter((i) => getEffectiveSemanticStatus(i) === "confirmed").length})`],
                            ["missing", `Missing (${analysis.review_items.filter((i) => getEffectiveSemanticStatus(i) === "missing").length})`],
                          ] as const
                        ).map(([key, lbl]) => (
                          <Chip key={key} active={reviewFilter === key} onClick={() => setReviewFilter(key)}>
                            {lbl}
                          </Chip>
                        ))}
                      </div>
                    );
                  })()}

                  {/* 0b. Spam & Scam Checks */}
                  {(reviewFilter === "all" || reviewFilter === "red_flags") &&
                    analysis.spam_report &&
                    analysis.spam_report.signals.length > 0 && (
                      <details className="review-group" open>
                        <summary>
                          <span>Spam &amp; scam checks ({analysis.spam_report.signals.length})</span>
                        </summary>
                        <div className="review-list">
                          {analysis.spam_report.signals.map((sp) => (
                            <article
                              key={`${sp.rule_id}-${sp.quote_span.start}`}
                              id={`review-card-sp-${sp.quote_span.start}`}
                              tabIndex={-1}
                              className="review-card review-card-missing"
                            >
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                                  <span className={`severity-pill severity-${sp.severity}`}>{sp.severity}</span>
                                  <Badge>{sp.category.replace("_", " ")}</Badge>
                                  <span className="origin-tag-pill">{formatOriginLabel(sp.quote_span.source)}</span>
                                </div>
                              </div>
                              <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", fontWeight: 600 }}>
                                Spam / scam check: flagged phrase
                              </p>
                              <div className="review-quote-block">
                                <span>“{sp.quote}”</span>
                              </div>
                              <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                                {sp.reason}
                              </p>
                            </article>
                          ))}
                        </div>
                      </details>
                    )}

                  {/* 0. Red Flags (Reviewable items with severity + quote + link to question) */}
                  {(reviewFilter === "all" || reviewFilter === "red_flags") && analysis.red_flags.length > 0 && (
                    <details className="review-group" open>
                      <summary>
                        <span>Red flags — watch out for ({analysis.red_flags.length})</span>
                      </summary>
                      <div className="review-list">
                        {analysis.red_flags.map((rf, rfIdx) => {
                          const sev = rf.severity || "warning";
                          return (
                            <article
                              key={`${rf.phrase}-${rf.quote_span.start}`}
                              id={`review-card-rf-${rf.quote_span.start}`}
                              tabIndex={-1}
                              className="review-card review-card-missing"
                            >
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                                  <StatusBadge status="red_flag" />
                                  <span className={`severity-pill severity-${sev}`}>
                                    {sev}
                                  </span>
                                  <span className="origin-tag-pill">{formatOriginLabel(rf.quote_span.source)}</span>
                                </div>
                                {rf.related_question_id && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => handleJumpToQuestion(rf.related_question_id!)}
                                  >
                                    Go to question
                                  </Button>
                                )}
                              </div>
                              <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", fontWeight: 600 }}>
                                Red flag #{rfIdx + 1}: watch out
                              </p>
                              <div className="review-quote-block">
                                <span>“{rf.phrase}”</span>
                              </div>
                              <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                                {rf.reason}
                              </p>
                            </article>
                          );
                        })}
                      </div>
                    </details>
                  )}

                  {/* 1. Needs Your Attention (Expanded, Strongest Weight) */}
                  {reviewFilter !== "red_flags" && (needsCheckItems.length > 0 || visibleConflicts.length > 0) && (
                    <details className="review-group review-group-needs_check" open>
                      <summary>
                        <span>
                          Needs your attention ({needsCheckItems.length} item{needsCheckItems.length === 1 ? "" : "s"}
                          {visibleConflicts.length > 0 ? `, ${visibleConflicts.length} disagreement` : ""})
                        </span>
                      </summary>
                      <div className="review-list">
                        {visibleConflicts.map((c) => {
                          const conflictQ =
                            analysis.questions.find((q) => q.id === `q-${c.id}`) ||
                            analysis.questions.find((q) => q.field === c.field);
                          return (
                            <div
                              key={c.id}
                              className="review-card review-card-needs_check"
                              style={{ background: "var(--needs-check-bg)" }}
                            >
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                <div style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                                  <StatusBadge status="needs_check" />
                                  <Badge>{c.field_label}</Badge>
                                  <Badge tone="changed">Conflict</Badge>
                                </div>
                                <Button variant="ghost" size="sm" onClick={() => void handleDismissConflict(c.id)}>
                                  Resolve / Dismiss
                                </Button>
                              </div>
                              <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", fontWeight: 600 }}>
                                {c.summary}
                              </p>
                              <div className="conflict-quotes-grid" aria-label={`Contradicting quotes for ${c.field_label}`}>
                                <div className="conflict-quote-box">
                                  <div style={{ fontSize: "var(--fs-12)", fontWeight: 700, color: "var(--text-muted)", marginBottom: "4px" }}>
                                    Statement A ({formatOriginLabel(c.span_a.source)})
                                  </div>
                                  <div>“{c.quote_a}”</div>
                                </div>
                                <div className="conflict-quote-box">
                                  <div style={{ fontSize: "var(--fs-12)", fontWeight: 700, color: "var(--text-muted)", marginBottom: "4px" }}>
                                    Statement B ({formatOriginLabel(c.span_b.source)})
                                  </div>
                                  <div>“{c.quote_b}”</div>
                                </div>
                              </div>
                              {conflictQ && (
                                <div style={{ marginTop: "8px", paddingTop: "6px", borderTop: "1px dashed var(--needs-check-border)", display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                  <span style={{ fontSize: "var(--fs-12)" }}>
                                    <strong>Clarification question:</strong> {conflictQ.question}
                                  </span>
                                  <CopyButton
                                    size="sm"
                                    variant="secondary"
                                    label="Copy question"
                                    getText={() => conflictQ.question}
                                    onCopied={() => showToast("Conflict question copied")}
                                  />
                                </div>
                              )}
                            </div>
                          );
                        })}
                        {needsCheckItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {/* 1b. Unverified Assumptions (quote not found) */}
                  {reviewFilter !== "red_flags" && assumptionItems.length > 0 && (
                    <details className="review-group" open>
                      <summary>
                        <span>Assumptions — unverified ({assumptionItems.length})</span>
                      </summary>
                      <div className="review-list">
                        {assumptionItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {/* 2. Unclear (Expanded) */}
                  {reviewFilter !== "red_flags" && unclearItems.length > 0 && (
                    <details className="review-group" open>
                      <summary>
                        <span>Unclear — needs specifics ({unclearItems.length})</span>
                      </summary>
                      <div className="review-list">
                        {unclearItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onDismissUnclear={() => void handleDismissUnclearItem(item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {/* 3. Superseded & Resolved by Reply */}
                  {resolvedByReplyItems.length > 0 && (
                    <details className="review-group">
                      <summary>
                        <span>Resolved by reply ({resolvedByReplyItems.length})</span>
                      </summary>
                      <div className="review-list">
                        {resolvedByReplyItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onJumpToReplacement={
                              item.resolved_by_item_id
                                ? () => handleJumpToReviewCard(item.resolved_by_item_id!)
                                : undefined
                            }
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {supersededItems.length > 0 && (
                    <details className="review-group">
                      <summary>
                        <span>Superseded by client correction ({supersededItems.length})</span>
                      </summary>
                      <div className="review-list">
                        {supersededItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onJumpToReplacement={
                              item.superseded_by
                                ? () => handleJumpToReviewCard(item.superseded_by!)
                                : undefined
                            }
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {/* 4. Confirmed (Collapsed by default with one-line summary!) */}
                  {confirmedItems.length > 0 && (
                    <details className="review-group" open={reviewFilter === "confirmed"}>
                      <summary>
                        <span>
                          {confirmedItems.length} confirmed:{" "}
                          <span style={{ fontWeight: 400, color: "var(--text-secondary)" }}>
                            {confirmedSummaryLine}
                            {confirmedItems.length > 4 ? "…" : ""}
                          </span>
                        </span>
                      </summary>
                      <div className="review-list">
                        {confirmedItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {/* 5. About the Client (Background context) */}
                  {contextItems.length > 0 && (
                    <details className="review-group">
                      <summary>
                        <span>About the client — background context ({contextItems.length})</span>
                      </summary>
                      <div className="review-list">
                        {contextItems.map((item) => (
                          <ReviewCard
                            key={item.id}
                            item={item}
                            isActive={activeItemId === item.id}
                            isHovered={hoveredItemId === item.id}
                            isEditing={editingReviewId === item.id}
                            onHover={setHoveredItemId}
                            onToggleEdit={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            onJumpToHighlight={() => handleJumpToHighlight(item.id)}
                            onSaveEdit={(p) => void handleUpdateReviewItem(item.id, p)}
                            onCancelEdit={() => setEditingReviewId(null)}
                          />
                        ))}
                      </div>
                    </details>
                  )}

                  {/* 6. Missing (Compact checklist, collapsed by default) */}
                  {missingItems.length > 0 && (
                    <details className="review-group" open={reviewFilter === "missing"}>
                      <summary>
                        <span>Missing decisions ({missingItems.length})</span>
                      </summary>
                      <ul className="missing-compact-list">
                        {missingItems.map((item) => (
                          <li key={item.id} id={`review-card-${item.id}`} className="missing-compact-row">
                            <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                              <StatusBadge status="missing" />
                              <strong>{item.field_label}</strong>
                              <span style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                                {item.note}
                              </span>
                            </div>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setEditingReviewId(editingReviewId === item.id ? null : item.id)}
                            >
                              {editingReviewId === item.id ? "Cancel" : "Fill in"}
                            </Button>
                            {editingReviewId === item.id && (
                              <div style={{ width: "100%" }}>
                                <ReviewItemEditor
                                  item={item}
                                  onSave={(p) => void handleUpdateReviewItem(item.id, p)}
                                  onCancel={() => setEditingReviewId(null)}
                                />
                              </div>
                            )}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>

                {/* TAB: BRIEF & VERSION DIFF + SCOPE CHECK */}
                <div role="tabpanel" aria-labelledby="tab-brief" hidden={activeTab !== "brief"}>
                  {(() => {
                    const todayStr = new Date().toLocaleDateString(undefined, {
                      year: "numeric",
                      month: "short",
                      day: "numeric",
                    });
                    const coreFields = [
                      "project_type",
                      "pages_or_scope",
                      "features",
                      "visual_style",
                      "deadline",
                      "budget",
                      "content_owner",
                      "revisions",
                      "definition_of_done",
                    ];
                    const coreBrief = effectiveBrief.filter((bf) => coreFields.includes(bf.field));
                    const confirmedCoreCnt = coreBrief.filter((bf) => bf.status === "confirmed" && bf.value.trim()).length;
                    const unclearCoreCnt = coreBrief.filter((bf) => bf.status !== "confirmed" && Boolean(bf.unclear_hint)).length;
                    const missingCoreCnt = Math.max(0, 9 - confirmedCoreCnt - unclearCoreCnt);
                    const confirmedSummary = effectiveBrief
                      .filter((bf) => bf.status === "confirmed" && bf.value.trim() && bf.field !== "about_client")
                      .map((bf) => `${bf.label}: ${bf.value.trim()}`)
                      .join(" · ");
                    const aboutClientFields = effectiveBrief.filter((bf) => bf.field === "about_client" || bf.field === "target_audience");
                    const openFields = coreBrief.filter((bf) => !(bf.status === "confirmed" && bf.value.trim()));

                    const briefGroups = [
                      {
                        title: "Scope and deliverables",
                        fields: ["project_type", "pages_or_scope", "platform_or_stack", "hosting_or_deployment"],
                      },
                      { title: "Features", fields: ["features", "integrations"] },
                      { title: "Visual style", fields: ["visual_style"] },
                      { title: "Timeline", fields: ["deadline"] },
                      { title: "Budget", fields: ["budget"] },
                      { title: "Responsibilities", fields: ["content_owner"] },
                      { title: "Terms", fields: ["revisions", "definition_of_done"] },
                    ];

                    return (
                      <div className="brief-doc">
                        <div className="brief-doc-header">
                          <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                              <Badge tone="brand">Draft</Badge>
                              <span style={{ fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                                {todayStr}
                              </span>
                              {lockedBrief && (
                                <Badge>
                                  Locked ({lockedBrief.version}) · {new Date(lockedBrief.lockedAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                                </Badge>
                              )}
                            </div>

                            <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                              {currentSnapshot && (
                                <CopyButton
                                  variant="primary"
                                  size="sm"
                                  label="Copy brief"
                                  getText={() => formatBriefAsText(currentSnapshot)}
                                  onCopied={() => showToast("Brief copied")}
                                />
                              )}
                              <Button variant="secondary" size="sm" onClick={handleLockBriefAsApproved}>
                                <Lock size={14} aria-hidden="true" />
                                <span>{lockedBrief ? "Update lock" : "Lock brief as approved"}</span>
                              </Button>
                              <Button variant="secondary" size="sm" onClick={handleExportMarkdown}>
                                <Download size={14} aria-hidden="true" />
                                <span>Export .md</span>
                              </Button>
                              <Button variant="secondary" size="sm" onClick={() => window.print()}>
                                <Printer size={14} aria-hidden="true" />
                                <span>Print</span>
                              </Button>
                            </div>
                          </div>

                          <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", fontWeight: 600, color: "var(--text-secondary)" }}>
                            {confirmedCoreCnt} of 9 fields confirmed. {unclearCoreCnt} unclear. {missingCoreCnt} missing.
                          </p>
                        </div>

                        <div className="brief-summary-line">
                          <strong>Summary:</strong>{" "}
                          {confirmedSummary || "No confirmed scope details yet — send clarifying questions before quoting."}
                        </div>

                        {aboutClientFields.length > 0 && (
                          <div className="brief-section-block">
                            <h3 className="brief-section-title">About the client</h3>
                            {aboutClientFields.map((bf) => (
                              <BriefDocumentFieldRow
                                key={bf.field}
                                field={bf}
                                isEditing={editingBriefField === bf.field}
                                onStartEdit={() => setEditingBriefField(bf.field)}
                                onCancelEdit={() => setEditingBriefField(null)}
                                onSaveEdit={(nextVal) => void handleSaveBriefFieldEdit(bf, nextVal)}
                              />
                            ))}
                          </div>
                        )}

                        {briefGroups.map((grp) => {
                          const groupFields = effectiveBrief.filter((bf) => grp.fields.includes(bf.field));
                          if (groupFields.length === 0) return null;
                          return (
                            <div key={grp.title} className="brief-section-block">
                              <h3 className="brief-section-title">{grp.title}</h3>
                              {groupFields.map((bf) => (
                                <BriefDocumentFieldRow
                                  key={bf.field}
                                  field={bf}
                                  isEditing={editingBriefField === bf.field}
                                  onStartEdit={() => setEditingBriefField(bf.field)}
                                  onCancelEdit={() => setEditingBriefField(null)}
                                  onSaveEdit={(nextVal) => void handleSaveBriefFieldEdit(bf, nextVal)}
                                />
                              ))}
                            </div>
                          );
                        })}

                        {openFields.length > 0 && (
                          <div className="brief-section-block">
                            <h3 className="brief-section-title">Open items ({openFields.length})</h3>
                            <ul style={{ margin: 0, paddingLeft: "18px", fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>
                              {openFields.map((bf) => (
                                <li key={bf.field}>
                                  <strong>{bf.label}:</strong>{" "}
                                  {bf.unclear_hint || "Not yet confirmed by client."}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {analysis.red_flags.length > 0 && (
                          <div className="brief-section-block">
                            <h3 className="brief-section-title">Red flags ({analysis.red_flags.length})</h3>
                            <ul style={{ margin: 0, paddingLeft: "18px", fontSize: "var(--fs-14)" }}>
                              {analysis.red_flags.map((rf) => (
                                <li key={`${rf.phrase}-${rf.quote_span.start}`}>
                                  <span className={`severity-pill severity-${rf.severity || "warning"}`} style={{ marginRight: "6px" }}>
                                    {rf.severity || "warning"}
                                  </span>
                                  <strong>“{rf.phrase}”</strong> — {rf.reason}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    );
                  })()}

                  {/* Shortcuts from Draft Brief to Approval, Version History & Scope Changes */}
                  <section className="scope-check-panel" aria-label="Brief governance shortcuts">
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
                      <div>
                        <strong style={{ fontSize: "var(--fs-14)" }}>
                          Approval status: {approvalStatus.replace("_", " ")}
                        </strong>
                        <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                          {lockedBrief
                            ? `Approved baseline (${lockedBrief.version}) locked for scope-change comparison.`
                            : "Record formal client sign-off, compare saved versions, or check later client requests for scope impact."}
                        </p>
                      </div>
                      <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                        <Button variant="secondary" size="sm" onClick={() => setActiveTab("approval")}>
                          Client Approval
                        </Button>
                        <Button variant="secondary" size="sm" onClick={() => setActiveTab("versions")}>
                          Version History ({versions.length})
                        </Button>
                        <Button variant="secondary" size="sm" onClick={() => setActiveTab("scope")}>
                          Scope Changes ({scopeChanges.length})
                        </Button>
                      </div>
                    </div>
                  </section>
                </div>

                {/* TAB: TRACEABILITY */}
                <div role="tabpanel" aria-labelledby="tab-traceability" hidden={activeTab !== "traceability"}>
                  <TraceabilityPanel
                    entries={effectiveTraceability}
                    onJumpToHighlight={handleJumpToHighlight}
                  />
                </div>

                {/* TAB: RISK ASSESSMENT */}
                <div role="tabpanel" aria-labelledby="tab-risk" hidden={activeTab !== "risk"}>
                  <RiskAssessmentPanel
                    riskReport={
                      analysis.risk_report ?? {
                        overall_risk: "low",
                        critical_count: 0,
                        high_count: 0,
                        medium_count: 0,
                        low_count: 0,
                        revision_policy: "not_mentioned",
                        summary: "Run an analysis to generate the risk report.",
                        items: [],
                      }
                    }
                    qualityCategories={analysis.readiness.quality_categories ?? []}
                    suggestions={analysis.readiness.suggestions ?? []}
                    onJumpToQuestion={handleJumpToQuestion}
                    readinessScore={(effectiveReadiness ?? analysis.readiness).score}
                    readinessLabel={(effectiveReadiness ?? analysis.readiness).grade_label}
                  />
                </div>

                {/* TAB: CLIENT APPROVAL */}
                <div role="tabpanel" aria-labelledby="tab-approval" hidden={activeTab !== "approval"}>
                  <ClientApprovalPanel
                    approvalStatus={approvalStatus}
                    approvalHistory={approvalHistory}
                    traceabilityEntries={effectiveTraceability}
                    requirementApprovals={requirementApprovals}
                    currentBrief={effectiveBrief}
                    readinessScore={(effectiveReadiness ?? analysis.readiness).score}
                    onRecordDecision={handleRecordApprovalDecision}
                    onUpdateRequirementApproval={(reqId, nextSt) => {
                      setRequirementApprovals((prev) => ({ ...prev, [reqId]: nextSt }));
                      const tr = effectiveTraceability.find((e) => e.id === reqId);
                      showToast(`${tr?.req_code || "Requirement"} marked ${nextSt.replace("_", " ")}`);
                    }}
                  />
                </div>

                {/* TAB: VERSIONS */}
                <div role="tabpanel" aria-labelledby="tab-versions" hidden={activeTab !== "versions"}>
                  <section className="scope-check-panel" aria-label="Version history and diff">
                    <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>
                      Version History ({versions.length})
                    </h3>
                    {versions.length < 2 ? (
                      <p style={{ margin: "8px 0 0", fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>
                        Analyze an initial message, then apply a client reply or record a brief approval to compare versions side-by-side.
                      </p>
                    ) : (() => {
                      const verA = versions.find((v) => v.id === diffFromId) || versions[0];
                      const verB = versions.find((v) => v.id === diffToId) || versions[versions.length - 1];
                      const diffRows = computeVersionDiff(verA, verB);
                      return (
                        <div style={{ marginTop: "8px" }}>
                          <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                            <select
                              aria-label="Compare from version"
                              className="ui-select"
                              value={verA.id}
                              onChange={(e) => setDiffFromId(e.target.value)}
                            >
                              {versions.map((v) => (
                                <option key={v.id} value={v.id}>
                                  {v.label} ({v.score}/100)
                                </option>
                              ))}
                            </select>
                            <span>→</span>
                            <select
                              aria-label="Compare to version"
                              className="ui-select"
                              value={verB.id}
                              onChange={(e) => setDiffToId(e.target.value)}
                            >
                              {versions.map((v) => (
                                <option key={v.id} value={v.id}>
                                  {v.label} ({v.score}/100)
                                </option>
                              ))}
                            </select>
                          </div>
                          <div className="diff-table-wrap">
                            <table className="diff-table">
                              <thead>
                                <tr>
                                  <th scope="col">Field</th>
                                  <th scope="col">{verA.label}</th>
                                  <th scope="col">{verB.label}</th>
                                </tr>
                              </thead>
                              <tbody>
                                {diffRows.map((d) => (
                                  <tr key={d.field} className={d.changed ? "diff-row-changed" : ""}>
                                    <td>{d.label}</td>
                                    <td>{d.beforeValue}</td>
                                    <td>{d.changed ? <strong>{d.afterValue}</strong> : d.afterValue}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </div>
                      );
                    })()}
                  </section>
                </div>

                {/* TAB: SCOPE CHANGE MANAGEMENT */}
                <div role="tabpanel" aria-labelledby="tab-scope" hidden={activeTab !== "scope"}>
                  <ScopeChangeManagementPanel
                    hasApprovedBaseline={Boolean(lockedBrief)}
                    baselineVersion={lockedBrief ? lockedBrief.version : "current-draft"}
                    laterMessageText={laterMessageText}
                    onChangeLaterMessage={setLaterMessageText}
                    replyMode={scopeReplyMode}
                    onChangeReplyMode={setScopeReplyMode}
                    scopeCheckLoading={scopeCheckLoading}
                    scopeCheckError={scopeCheckError}
                    latestResult={scopeCheckResult}
                    scopeHistory={scopeChanges}
                    onRunScopeCheck={() => void handleRunScopeCheck()}
                    onUpdateItemDecision={handleUpdateScopeItemDecision}
                  />
                </div>

                {/* TAB: CHECKLIST */}
                <div role="tabpanel" aria-labelledby="tab-checklist" hidden={activeTab !== "checklist"}>
                  {(() => {
                    const coreFields = [
                      "project_type",
                      "pages_or_scope",
                      "features",
                      "visual_style",
                      "deadline",
                      "budget",
                      "content_owner",
                      "revisions",
                      "definition_of_done",
                    ];
                    const confirmedCoreCnt = editableBrief.filter(
                      (bf) => coreFields.includes(bf.field) && bf.status === "confirmed" && bf.value.trim()
                    ).length;

                    return (
                      <div>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "10px" }}>
                          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                            <Badge>Deliverables &amp; Scope Checklist</Badge>
                            <strong style={{ fontSize: "var(--fs-14)" }}>
                              {confirmedCoreCnt} of 9 confirmed
                            </strong>
                          </div>
                          {currentSnapshot && (
                            <CopyButton
                              variant="secondary"
                              size="sm"
                              label="Copy checklist"
                              getText={() => formatChecklistAsText(currentSnapshot)}
                              onCopied={() => showToast("Checklist copied")}
                            />
                          )}
                        </div>

                        <div className="checklist-section">
                          <h3>Confirmed ({editableChecklist.length})</h3>
                          {editableChecklist.length === 0 ? (
                            <p style={{ margin: 0, fontSize: "var(--fs-14)", color: "var(--text-muted)" }}>
                              No confirmed deliverables yet.
                            </p>
                          ) : (
                            <ul className="checklist-items">
                              {editableChecklist.map((c, idx) => (
                                <li key={c.id} style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "var(--fs-14)" }}>
                                  <input
                                    type="checkbox"
                                    id={`chk-box-${c.id}`}
                                    checked={c.checked}
                                    onChange={(e) => {
                                      const nextChecked = e.target.checked;
                                      setChecklistEdited(true);
                                      setCheckedChecklistMap((prev) => ({ ...prev, [c.id]: nextChecked }));
                                      setEditableChecklist((prev) =>
                                        prev.map((row, i) => (i === idx ? { ...row, checked: nextChecked } : row))
                                      );
                                    }}
                                  />
                                  <label htmlFor={`chk-box-${c.id}`}>{c.text}</label>
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>

                        <div className="checklist-section">
                          <h3>To confirm ({analysis.checklist_to_confirm.length})</h3>
                          {analysis.checklist_to_confirm.length === 0 ? (
                            <p style={{ margin: 0, fontSize: "var(--fs-14)", color: "var(--confirmed-text)" }}>
                              All key items confirmed!
                            </p>
                          ) : (
                            <ul className="checklist-items">
                              {analysis.checklist_to_confirm.map((t) => (
                                <li key={t.id} className="checklist-tbc-row">
                                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "6px", flexWrap: "wrap" }}>
                                    <span>[ ] {t.text}</span>
                                    {t.impact && <Badge>{t.impact} impact</Badge>}
                                  </div>
                                  {t.reason && (
                                    <span className="checklist-tbc-reason">{t.reason}</span>
                                  )}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>

                        <div className="checklist-section">
                          <h3>Watch out for ({analysis.red_flags.length})</h3>
                          {analysis.red_flags.length === 0 ? (
                            <p style={{ margin: 0, fontSize: "var(--fs-14)", color: "var(--text-muted)" }}>
                              No red flags detected.
                            </p>
                          ) : (
                            <ul className="checklist-items">
                              {analysis.red_flags.map((rf) => {
                                const sev = rf.severity || "warning";
                                return (
                                  <li key={`${rf.phrase}-${rf.quote_span.start}`} className="checklist-tbc-row">
                                    <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
                                      <span className={`severity-pill severity-${sev}`}>{sev}</span>
                                      <strong>“{rf.phrase}”</strong>
                                    </div>
                                    <span className="checklist-tbc-reason">{rf.reason}</span>
                                  </li>
                                );
                              })}
                            </ul>
                          )}
                        </div>
                      </div>
                    );
                  })()}
                </div>
              </div>
            </Card>
          )}
        </section>

        {/* Print-only Sheet */}
        {currentSnapshot && (
          <section className="print-only-sheet" aria-label="Printable brief summary">
            <h1>BriefReady — Draft Project Brief</h1>
            <p>
              Project Readiness: {currentSnapshot.readiness.score}/100 ({currentSnapshot.readiness.grade_label})
            </p>
            <p style={{ fontSize: "11px" }}>
              Decision-support indicator, not a guarantee that a project is safe to accept.
            </p>
            <table>
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Value</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {effectiveBrief.map((bf) => (
                  <tr key={bf.field}>
                    <td>{bf.label}{bf.approved_change ? " (approved change)" : ""}</td>
                    <td>{displayBriefFieldValue(bf)}</td>
                    <td>{bf.status === "confirmed" ? "Confirmed" : "To be confirmed"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <h2>Questions for Client</h2>
            <ol>
              {editableQuestions.map((q) => (
                <li key={q.id}>{q.question}</li>
              ))}
            </ol>
          </section>
        )}
      </main>

      {/* Mobile Sticky Bottom Action Bar (1 Primary Action) */}
      <div className="mobile-bottom-bar no-print" role="region" aria-label="Mobile quick action">
        {!analysis || mobileSegment === "input" ? (
          <>
            <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
              {analysis ? "Ready to re-check" : "Step 1: Paste message"}
            </span>
            <Button
              variant="primary"
              size="md"
              loading={loading}
              onClick={() => void runAnalysis({ isReplyUpdate: false })}
            >
              Analyse message
            </Button>
          </>
        ) : mobileSegment === "brief" ? (
          <>
            <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
              Draft Brief ready
            </span>
            <CopyButton
              variant="primary"
              label="Copy brief"
              getText={() => (currentSnapshot ? formatBriefAsText(currentSnapshot) : "")}
              onCopied={() => showToast("Brief copied")}
            />
          </>
        ) : (
          <>
            <span style={{ fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
              {visibleQuestions.length} questions ready
            </span>
            <CopyButton
              variant="primary"
              label="Copy questions to send"
              getText={() => previewQuestionsText}
              onCopied={() => {
                setHasCopiedQuestions(true);
                showToast(`${visibleQuestions.length} questions copied`);
              }}
            />
          </>
        )}
      </div>
        </>
      )}

      {/* First-Run 3-Step Keyboard-Accessible Tour */}
      <Dialog
        open={tourOpen}
        title={`Welcome to BriefReady (${tourStep + 1} of 3)`}
        onClose={dismissTour}
      >
        {tourStep === 0 && (
          <p>
            <strong>Step 1 — Paste:</strong> Drop in a client email, chat message, or choose an
            example. Drafts stay strictly in your browser.
          </p>
        )}
        {tourStep === 1 && (
          <p>
            <strong>Step 2 — Review:</strong> Confirmed facts, Needs-check disagreements, and Unclear
            terms are tied to verified client quotes.
          </p>
        )}
        {tourStep === 2 && (
          <p>
            <strong>Step 3 — Send &amp; Update:</strong> Copy the top ranked questions in one click,
            send them, and paste the client&apos;s reply to resolve gaps.
          </p>
        )}
        <div style={{ display: "flex", justifyContent: "space-between", marginTop: "16px", gap: "8px" }}>
          <Button variant="ghost" size="sm" onClick={dismissTour}>
            Skip tour
          </Button>
          <div style={{ display: "flex", gap: "8px" }}>
            {tourStep > 0 && (
              <Button variant="secondary" size="sm" onClick={() => setTourStep((s) => s - 1)}>
                Back
              </Button>
            )}
            {tourStep < 2 ? (
              <Button variant="primary" size="sm" onClick={() => setTourStep((s) => s + 1)}>
                Next
              </Button>
            ) : (
              <Button variant="primary" size="sm" onClick={dismissTour}>
                Get started
              </Button>
            )}
          </div>
        </div>
      </Dialog>

      <Dialog
        open={Boolean(pendingImport)}
        onClose={() => setPendingImport(null)}
        title="Duplicate projects found during import"
      >
        {pendingImport && (
          <div style={{ display: "grid", gap: "12px" }}>
            <p style={{ margin: 0, fontSize: "0.88rem", color: "var(--text-secondary)" }}>
              Some projects in this backup match existing project IDs or names (
              {pendingImport.duplicateNames.slice(0, 3).join(", ")}
              {pendingImport.duplicateNames.length > 3
                ? `, +${pendingImport.duplicateNames.length - 3} more`
                : ""}
              ). Existing projects will not be overwritten.
            </p>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", justifyContent: "flex-end" }}>
              <Button variant="ghost" size="sm" onClick={() => setPendingImport(null)}>
                Cancel
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => finalizeProjectsImport(pendingImport, "skip")}
              >
                Skip duplicates
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => finalizeProjectsImport(pendingImport, "keep_copy")}
              >
                Keep both (import as copy)
              </Button>
            </div>
          </div>
        )}
      </Dialog>

      <Toast
        message={toastState?.message ?? null}
        onUndo={
          toastState?.undoAction
            ? () => {
                toastState.undoAction?.();
                setToastState(null);
              }
            : undefined
        }
        onDismiss={() => setToastState(null)}
      />

      <footer className="app-footer no-print">
        <span>BriefReady · Every point is checked against your client&apos;s words</span>
        <span>
          Saved in this browser only. Not synced across devices and can be cleared by your browser.
          Export a backup regularly.
        </span>
      </footer>
    </div>
  );
}

function QuestionEditor({
  initialText,
  onSave,
  onCancel,
}: {
  initialText: string;
  onSave: (text: string) => void;
  onCancel: () => void;
}) {
  const [val, setVal] = useState(initialText);
  return (
    <div>
      <textarea
        rows={2}
        className="ui-textarea"
        aria-label="Edit client question"
        value={val}
        onChange={(e) => setVal(e.target.value)}
      />
      <div style={{ display: "flex", gap: "6px", marginTop: "6px" }}>
        <Button variant="primary" size="sm" onClick={() => onSave(val)}>
          Save
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function QuestionAnswerInput({
  fieldLabel,
  onSubmit,
  onCancel,
}: {
  fieldLabel: string;
  onSubmit: (answer: string) => void;
  onCancel: () => void;
}) {
  const [answer, setAnswer] = useState("");
  return (
    <div style={{ marginTop: "8px", paddingTop: "8px", borderTop: "1px dashed var(--border-subtle)" }}>
      <label style={{ display: "block", fontSize: "var(--fs-12)", fontWeight: 600, marginBottom: "4px" }}>
        Client&apos;s answer for {fieldLabel}
      </label>
      <input
        type="text"
        className="ui-input"
        style={{ fontSize: "var(--fs-14)" }}
        placeholder={`Paste client's reply for ${fieldLabel.toLowerCase()}...`}
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
      />
      <div style={{ display: "flex", gap: "6px", marginTop: "6px" }}>
        <Button variant="primary" size="sm" disabled={!answer.trim()} onClick={() => onSubmit(answer)}>
          Apply answer
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function ReviewCard({
  item,
  isActive,
  isHovered,
  isEditing,
  onHover,
  onToggleEdit,
  onDismissUnclear,
  onJumpToHighlight,
  onJumpToReplacement,
  onSaveEdit,
  onCancelEdit,
}: {
  item: ReviewItem;
  isActive: boolean;
  isHovered: boolean;
  isEditing: boolean;
  onHover: (id: string | null) => void;
  onToggleEdit: () => void;
  onDismissUnclear?: () => void;
  onJumpToHighlight: () => void;
  onJumpToReplacement?: () => void;
  onSaveEdit: (patch: Partial<Pick<ReviewItem, "status" | "summary" | "quote">>) => void;
  onCancelEdit: () => void;
}) {
  const eff = getEffectiveSemanticStatus(item);
  const sourceLabel = item.source ?? (item.detected_by === "llm" ? "model" : item.detected_by);
  const conf = item.confidence ?? (sourceLabel === "both" && !item.disagreement ? "high" : "medium");
  const ruleOrReason = [item.rule_id, item.reason_code].filter(Boolean).join(" · ") || "—";

  return (
    <article
      id={`review-card-${item.id}`}
      tabIndex={-1}
      className={`review-card review-card-${eff} ${isActive ? "is-highlighted" : ""} ${isHovered ? "is-hovered" : ""}`.trim()}
      onMouseEnter={() => onHover(item.id)}
      onMouseLeave={() => onHover(null)}
      onFocus={() => onHover(item.id)}
      onBlur={() => onHover(null)}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
          <StatusBadge status={eff} />
          <Badge>{item.field_label}</Badge>
          {item.quote_flag && <Badge tone="changed">{item.quote_flag}</Badge>}
          {item.quote_span && item.quote_verified !== false && (
            <span className="origin-tag-pill">{formatOriginLabel(item.quote_span.source)}</span>
          )}
          {item.normalized_display && <Badge tone="brand">Normalized: {item.normalized_display}</Badge>}
          {item.deliverable_group && <Badge>{item.deliverable_group}</Badge>}
          {item.speaker && <Badge>Speaker: {item.speaker}</Badge>}
          {item.detected_by === "user" && <Badge tone="changed">edited</Badge>}
        </div>

        <div style={{ display: "flex", gap: "4px", alignItems: "center" }}>
          {eff === "unclear" && onDismissUnclear && (
            <Button variant="ghost" size="sm" onClick={onDismissUnclear}>
              Dismiss
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={onToggleEdit}>
            <Edit3 size={13} aria-hidden="true" />
            <span>{isEditing ? "Cancel" : "Edit"}</span>
          </Button>
        </div>
      </div>

      <p style={{ margin: "6px 0 0", fontSize: "var(--fs-14)", fontWeight: 600 }}>
        {item.summary}
      </p>

      {item.quote && item.quote_verified !== false && item.status !== "assumption" && (
        <div className="review-quote-block">
          <button
            type="button"
            className="review-quote-btn"
            onClick={onJumpToHighlight}
            title="Scroll to quote in original text"
          >
            “{item.quote}”
          </button>
        </div>
      )}
      {item.quote && item.quote_verified === false && item.status !== "assumption" && (
        <p style={{ margin: "6px 0 0", fontSize: "var(--fs-12)", color: "var(--unclear-text)" }}>
          Possible matching wording located for review: “{item.quote}” (unverified — confirm manually).
        </p>
      )}

      {item.conflict_reason && (
        <p style={{ margin: "6px 0 0", fontSize: "var(--fs-12)", color: "var(--needs-check-text)", fontWeight: 600 }}>
          {item.conflict_reason}
        </p>
      )}

      {!item.conflict_reason && item.note && (
        <p style={{ margin: "4px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
          {item.note}
        </p>
      )}

      {onJumpToReplacement && (
        <Button variant="ghost" size="sm" onClick={onJumpToReplacement} style={{ marginTop: "4px" }}>
          <ArrowDownRight size={13} aria-hidden="true" />
          <span>See replacement</span>
        </Button>
      )}

      <details className="why-popover">
        <summary>
          <span>Why this label?</span>
          <Badge>
            <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
              {conf === "high" ? (
                <CheckCircle2 size={12} aria-hidden="true" />
              ) : conf === "check" ? (
                <AlertTriangle size={12} aria-hidden="true" />
              ) : (
                <HelpCircle size={12} aria-hidden="true" />
              )}
              <span>{conf}</span>
            </span>
          </Badge>
        </summary>
        <div className="why-popover-body">
          <div>
            <strong>Source:</strong> {sourceLabel}
          </div>
          <div>
            <strong>Rule / Reason:</strong> <code>{ruleOrReason}</code>
          </div>
          <div>
            <strong>Cue word:</strong> {item.cue_word ? <code>{item.cue_word}</code> : "none"}
          </div>
          <div>
            <strong>Span:</strong>{" "}
            {item.quote_span
              ? `${item.quote_span.source} [${item.quote_span.start}:${item.quote_span.end}]`
              : "none"}
          </div>
        </div>
      </details>

      {isEditing && (
        <ReviewItemEditor item={item} onSave={onSaveEdit} onCancel={onCancelEdit} />
      )}
    </article>
  );
}

function ReviewItemEditor({
  item,
  onSave,
  onCancel,
}: {
  item: ReviewItem;
  onSave: (patch: Partial<Pick<ReviewItem, "status" | "summary" | "quote">>) => void;
  onCancel: () => void;
}) {
  const [status, setStatus] = useState<ItemStatus>(item.status);
  const [summary, setSummary] = useState(item.summary);
  const [quote, setQuote] = useState(item.quote || "");

  return (
    <div style={{ marginTop: "10px", paddingTop: "10px", borderTop: "1px solid var(--border-subtle)" }}>
      <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap", marginBottom: "6px" }}>
        <label style={{ fontSize: "var(--fs-12)", fontWeight: 600 }}>
          Status:{" "}
          <select
            className="ui-select"
            value={status}
            onChange={(e) => setStatus(e.target.value as ItemStatus)}
          >
            <option value="confirmed">Confirmed</option>
            <option value="assumption">Assumption</option>
            <option value="unclear">Unclear</option>
            <option value="missing">Missing</option>
          </select>
        </label>
      </div>
      <input
        type="text"
        className="ui-input"
        style={{ fontSize: "var(--fs-14)", marginBottom: "6px" }}
        aria-label="Edit item summary"
        value={summary}
        onChange={(e) => setSummary(e.target.value)}
      />
      <input
        type="text"
        className="ui-input"
        style={{ fontSize: "var(--fs-14)" }}
        aria-label="Edit quote"
        value={quote}
        onChange={(e) => setQuote(e.target.value)}
      />
      <div style={{ display: "flex", gap: "6px", marginTop: "8px" }}>
        <Button variant="primary" size="sm" onClick={() => onSave({ status, summary, quote: quote || null })}>
          Save
        </Button>
        <Button variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

function BriefDocumentFieldRow({
  field,
  isEditing,
  onStartEdit,
  onSaveEdit,
  onCancelEdit,
}: {
  field: BriefField;
  isEditing: boolean;
  onStartEdit: () => void;
  onSaveEdit: (nextValue: string) => void;
  onCancelEdit: () => void;
}) {
  const [draftVal, setDraftVal] = useState(field.value);

  useEffect(() => {
    setDraftVal(field.value);
  }, [field.value, isEditing]);

  return (
    <div className="brief-field-row">
      <div className="brief-field-head">
        <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
          <strong style={{ fontSize: "var(--fs-14)" }}>{field.label}</strong>
          {field.approved_change && <Badge tone="brand">approved change</Badge>}
          {field.edited_by_user && <Badge tone="changed">edited by you</Badge>}
        </div>
        {!isEditing && (
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Edit ${field.label}`}
            onClick={onStartEdit}
          >
            <Edit3 size={13} aria-hidden="true" />
            <span>Edit</span>
          </Button>
        )}
      </div>

      {isEditing ? (
        <div style={{ marginTop: "4px" }}>
          <input
            type="text"
            className="ui-input"
            aria-label={`Value for ${field.label}`}
            value={draftVal}
            onChange={(e) => setDraftVal(e.target.value)}
            placeholder="Leave blank if unresolved"
          />
          <div style={{ display: "flex", gap: "6px", marginTop: "6px" }}>
            <Button variant="primary" size="sm" onClick={() => onSaveEdit(draftVal)}>
              Save
            </Button>
            <Button variant="ghost" size="sm" onClick={onCancelEdit}>
              Cancel
            </Button>
          </div>
        </div>
      ) : field.value && field.value.trim() ? (
        <div>
          <p className="brief-confirmed-val">{field.value}</p>
          {field.normalized_display && (
            <p style={{ margin: "2px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
              Normalized: <strong>{field.normalized_display}</strong>
            </p>
          )}
        </div>
      ) : (
        <p className="brief-muted-tbc">
          <span>To be confirmed</span>
          {field.unclear_hint ? ` — ${field.unclear_hint}` : ""}
        </p>
      )}
    </div>
  );
}
