import type { ProjectWorkspace } from "./types";

export const EXPORT_SCHEMA_VERSION = 1;
export const MAX_IMPORT_FILE_BYTES = 5 * 1024 * 1024; // 5 MB safety limit

export interface BriefReadyExportBundle {
  app: "BriefReady";
  schema_version: number;
  exported_at: string;
  projects: ProjectWorkspace[];
}

export interface StorageHealth {
  available: boolean;
  error: string | null;
}

export interface StorageWriteResult {
  ok: boolean;
  quotaExceeded: boolean;
  error: string | null;
}

export function getStorageAdapter(): Storage | null {
  try {
    if (typeof globalThis !== "undefined" && "localStorage" in globalThis && globalThis.localStorage) {
      return globalThis.localStorage;
    }
  } catch {
    return null;
  }
  return null;
}

export function checkStorageHealth(storageArg?: Storage | null): StorageHealth {
  const store = storageArg === undefined ? getStorageAdapter() : storageArg;
  if (!store) {
    return {
      available: false,
      error: "Browser localStorage is unavailable. Drafts work for this session only — export a JSON backup before closing.",
    };
  }
  const probeKey = "__briefready_storage_probe__";
  try {
    store.setItem(probeKey, "1");
    store.removeItem(probeKey);
    return { available: true, error: null };
  } catch (err) {
    const isQuota = isQuotaError(err);
    return {
      available: false,
      error: isQuota
        ? "Browser storage quota is full. Free up space or export your projects as JSON."
        : "Browser localStorage is blocked or read-only. Changes will not persist after closing this tab.",
    };
  }
}

export function isQuotaError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const name = "name" in err ? String((err as { name?: unknown }).name) : "";
  const code = "code" in err ? Number((err as { code?: unknown }).code) : 0;
  const msg = "message" in err ? String((err as { message?: unknown }).message).toLowerCase() : "";
  return (
    name === "QuotaExceededError" ||
    name === "NS_ERROR_DOM_QUOTA_REACHED" ||
    code === 22 ||
    code === 1014 ||
    msg.includes("quota")
  );
}

export function safeStorageGetItem(key: string, storageArg?: Storage | null): string | null {
  const store = storageArg === undefined ? getStorageAdapter() : storageArg;
  if (!store) return null;
  try {
    return store.getItem(key);
  } catch {
    return null;
  }
}

export function safeStorageSetItem(
  key: string,
  value: string,
  storageArg?: Storage | null
): StorageWriteResult {
  const store = storageArg === undefined ? getStorageAdapter() : storageArg;
  if (!store) {
    return {
      ok: false,
      quotaExceeded: false,
      error: "Browser storage is unavailable. Changes apply to this session only.",
    };
  }
  try {
    store.setItem(key, value);
    return { ok: true, quotaExceeded: false, error: null };
  } catch (err) {
    const quotaExceeded = isQuotaError(err);
    return {
      ok: false,
      quotaExceeded,
      error: quotaExceeded
        ? "Browser storage is full — export a JSON backup and delete old projects to save changes."
        : "Could not write to browser storage. Changes apply to this session only.",
    };
  }
}

export function safeStorageRemoveItem(key: string, storageArg?: Storage | null): void {
  const store = storageArg === undefined ? getStorageAdapter() : storageArg;
  if (!store) return;
  try {
    store.removeItem(key);
  } catch {
    // ignore storage removal failure
  }
}

const SENSITIVE_KEY_RE = /(?:api_?key|secret|password|token|credential|auth_?header)/i;

function sanitizeExportValue(val: unknown): unknown {
  if (Array.isArray(val)) return val.map(sanitizeExportValue);
  if (val && typeof val === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(val as Record<string, unknown>)) {
      if (k === "__proto__" || k === "constructor" || k === "prototype") continue;
      if (SENSITIVE_KEY_RE.test(k)) continue;
      out[k] = sanitizeExportValue(v);
    }
    return out;
  }
  return val;
}

export function buildProjectsExportBundle(projects: ProjectWorkspace[]): BriefReadyExportBundle {
  const cleanProjects = projects.map((p) => sanitizeExportValue(p) as ProjectWorkspace);
  return {
    app: "BriefReady",
    schema_version: EXPORT_SCHEMA_VERSION,
    exported_at: new Date().toISOString(),
    projects: cleanProjects,
  };
}

export type ImportDuplicateResolution = "keep_copy" | "skip";

export type ValidatedImportBundle = {
  ok: true;
  bundle: BriefReadyExportBundle;
  duplicateIds: string[];
  duplicateNames: string[];
};

export type ImportValidationResult =
  | ValidatedImportBundle
  | {
      ok: false;
      error: string;
    };

function isSafeString(v: unknown, maxLen = 50000): v is string {
  return typeof v === "string" && v.length <= maxLen;
}

function normalizeImportedProject(raw: unknown): ProjectWorkspace | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const obj = raw as Record<string, unknown>;
  if (!isSafeString(obj.id, 128) || !obj.id.trim()) return null;
  if (!isSafeString(obj.name, 200) || !obj.name.trim()) return null;

  const approvalStatus =
    obj.approvalStatus === "approved" ||
    obj.approvalStatus === "changes_requested" ||
    obj.approvalStatus === "rejected"
      ? obj.approvalStatus
      : "draft";

  const replies = Array.isArray(obj.replies)
    ? obj.replies.filter((r): r is string => typeof r === "string").slice(0, 3)
    : [""];

  return {
    id: obj.id.trim(),
    name: obj.name.trim(),
    clientName: typeof obj.clientName === "string" ? obj.clientName.slice(0, 200) : "",
    yourName: typeof obj.yourName === "string" ? obj.yourName.slice(0, 200) : "",
    archived: Boolean(obj.archived),
    createdAt: typeof obj.createdAt === "string" ? obj.createdAt : new Date().toISOString(),
    updatedAt: typeof obj.updatedAt === "string" ? obj.updatedAt : new Date().toISOString(),
    requestText: typeof obj.requestText === "string" ? obj.requestText : "",
    replies: replies.length > 0 ? replies : [""],
    analysis:
      obj.analysis && typeof obj.analysis === "object" && !Array.isArray(obj.analysis)
        ? (sanitizeExportValue(obj.analysis) as ProjectWorkspace["analysis"])
        : null,
    editableBrief: Array.isArray(obj.editableBrief)
      ? (sanitizeExportValue(obj.editableBrief) as ProjectWorkspace["editableBrief"])
      : [],
    editableChecklist: Array.isArray(obj.editableChecklist)
      ? (sanitizeExportValue(obj.editableChecklist) as ProjectWorkspace["editableChecklist"])
      : [],
    checkedChecklistMap:
      obj.checkedChecklistMap && typeof obj.checkedChecklistMap === "object" && !Array.isArray(obj.checkedChecklistMap)
        ? (sanitizeExportValue(obj.checkedChecklistMap) as Record<string, boolean>)
        : {},
    editableQuestions: Array.isArray(obj.editableQuestions)
      ? (sanitizeExportValue(obj.editableQuestions) as ProjectWorkspace["editableQuestions"])
      : [],
    approvalStatus,
    approvalHistory: Array.isArray(obj.approvalHistory)
      ? (sanitizeExportValue(obj.approvalHistory) as ProjectWorkspace["approvalHistory"])
      : [],
    requirementApprovals:
      obj.requirementApprovals && typeof obj.requirementApprovals === "object" && !Array.isArray(obj.requirementApprovals)
        ? (sanitizeExportValue(obj.requirementApprovals) as ProjectWorkspace["requirementApprovals"])
        : {},
    versions: Array.isArray(obj.versions)
      ? (sanitizeExportValue(obj.versions) as ProjectWorkspace["versions"])
      : [],
    scopeChanges: Array.isArray(obj.scopeChanges)
      ? (sanitizeExportValue(obj.scopeChanges) as ProjectWorkspace["scopeChanges"])
      : [],
  };
}

export function validateAndParseProjectsImport(
  rawText: string,
  existingProjects: ProjectWorkspace[]
): ImportValidationResult {
  if (!rawText || !rawText.trim()) {
    return { ok: false, error: "Import failed: file is empty." };
  }
  if (rawText.length > MAX_IMPORT_FILE_BYTES) {
    return { ok: false, error: "Import failed: file exceeds the 5 MB safety limit." };
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(rawText);
  } catch {
    return { ok: false, error: "Import failed: file is not valid JSON." };
  }

  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    return { ok: false, error: "Import failed: expected a BriefReady JSON backup object." };
  }

  const obj = parsed as Record<string, unknown>;
  if (obj.app !== "BriefReady") {
    return { ok: false, error: "Import failed: not a recognized BriefReady export file." };
  }
  if (obj.schema_version !== EXPORT_SCHEMA_VERSION) {
    return {
      ok: false,
      error: `Import failed: unsupported backup version (${String(obj.schema_version ?? "missing")}). Expected version ${EXPORT_SCHEMA_VERSION}.`,
    };
  }
  if (!Array.isArray(obj.projects) || obj.projects.length === 0) {
    return { ok: false, error: "Import failed: backup file contains no projects." };
  }

  const normalized: ProjectWorkspace[] = [];
  const seenIds = new Set<string>();
  for (let i = 0; i < obj.projects.length; i++) {
    const p = normalizeImportedProject(obj.projects[i]);
    if (!p) {
      return {
        ok: false,
        error: `Import failed: project entry #${i + 1} is missing a valid id or name.`,
      };
    }
    if (seenIds.has(p.id)) {
      return {
        ok: false,
        error: `Import failed: duplicate project ID "${p.id}" inside backup file.`,
      };
    }
    seenIds.add(p.id);
    normalized.push(p);
  }

  const existingIds = new Set(existingProjects.map((p) => p.id));
  const duplicateIds: string[] = [];
  const duplicateNames: string[] = [];
  for (const p of normalized) {
    if (existingIds.has(p.id)) {
      duplicateIds.push(p.id);
      duplicateNames.push(p.name);
    }
  }

  return {
    ok: true,
    bundle: {
      app: "BriefReady",
      schema_version: EXPORT_SCHEMA_VERSION,
      exported_at: typeof obj.exported_at === "string" ? obj.exported_at : new Date().toISOString(),
      projects: normalized,
    },
    duplicateIds,
    duplicateNames,
  };
}

export function mergeImportedProjects(
  existingProjects: ProjectWorkspace[],
  importedProjects: ProjectWorkspace[],
  duplicateResolution: "keep_copy" | "skip"
): { merged: ProjectWorkspace[]; importedCount: number; skippedCount: number } {
  const existingIds = new Set(existingProjects.map((p) => p.id));
  const added: ProjectWorkspace[] = [];
  let skippedCount = 0;

  for (const proj of importedProjects) {
    if (!existingIds.has(proj.id)) {
      existingIds.add(proj.id);
      added.push(proj);
      continue;
    }
    if (duplicateResolution === "skip") {
      skippedCount += 1;
      continue;
    }
    // Keep both (import as copy with a unique ID and clear label)
    let copyIdx = 1;
    let candidateId = `${proj.id}-copy-${Date.now()}-${copyIdx}`;
    while (existingIds.has(candidateId)) {
      copyIdx += 1;
      candidateId = `${proj.id}-copy-${Date.now()}-${copyIdx}`;
    }
    existingIds.add(candidateId);
    added.push({
      ...proj,
      id: candidateId,
      name: `${proj.name} (Imported copy)`,
      updatedAt: new Date().toISOString(),
    });
  }

  return {
    merged: [...added, ...existingProjects],
    importedCount: added.length,
    skippedCount,
  };
}
