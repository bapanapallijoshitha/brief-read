import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..", "..");
const FRONTEND_SRC = path.join(REPO_ROOT, "frontend", "src");

const require = createRequire(import.meta.url);
const ts = require(path.join(REPO_ROOT, "frontend", "node_modules", "typescript"));

function loadTsModule(relPath, mocks = {}) {
  const fullPath = path.join(FRONTEND_SRC, relPath);
  let source = fs.readFileSync(fullPath, "utf8");
  // Replace Vite env reference so CJS transpilation runs cleanly under Node
  source = source.replace(/import\.meta\.env\.VITE_API_BASE_URL/g, '""');
  const transpiled = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2020,
      esModuleInterop: true,
    },
    fileName: fullPath,
  });

  const mod = { exports: {} };
  const localRequire = (spec) => {
    if (spec in mocks) return mocks[spec];
    if (spec === "./types") return {};
    throw new Error(`Unexpected require inside ${relPath}: ${spec}`);
  };
  const fn = new vm.Script(
    `(function(exports, require, module, __filename, __dirname) {\n${transpiled.outputText}\n})`,
    { filename: fullPath }
  ).runInThisContext();
  fn(mod.exports, localRequire, mod, fullPath, path.dirname(fullPath));
  return mod.exports;
}

const storageMod = loadTsModule("storage.ts");
const apiMod = loadTsModule("api.ts");

function makeSampleProject(overrides = {}) {
  return {
    id: "proj-test-1",
    name: "Acme Portal",
    clientName: "Alice",
    yourName: "Sam",
    archived: false,
    createdAt: "2026-12-01T10:00:00.000Z",
    updatedAt: "2026-12-10T10:00:00.000Z",
    requestText: "Build a 5-page marketing website using React in 2 weeks. Budget Rs 50,000.",
    replies: ["Please also add a blog page and change timeline to 10 days."],
    analysis: {
      analysis_id: "an-1",
      language_notice: { detected: "English", is_mixed: false, confidence: "high", message: null },
      verification: {
        provider: "groq",
        model_name: "openai/gpt-oss-20b",
        llm_attempted: true,
        llm_succeeded: true,
        analysis_mode: "hybrid_ai",
        verified_quotes_count: 2,
        total_items: 3,
      },
      readiness: {
        score: 78,
        max_score: 100,
        grade_label: "Clarification recommended",
        breakdown: [
          {
            field: "budget",
            label: "Budget",
            earned: 15,
            weight: 15,
            status: "confirmed",
          },
        ],
        penalties: ["Revision policy unspecified (-8)"],
      },
      brief: [
        {
          field: "budget",
          label: "Budget",
          value: "Rs 50,000",
          status: "confirmed",
          quotes: ["Budget Rs 50,000"],
          section: "commercials",
        },
        {
          field: "deadline",
          label: "Timeline / Deadline",
          value: "in 2 weeks",
          status: "confirmed",
          quotes: ["in 2 weeks"],
          section: "timeline",
        },
        {
          field: "features",
          label: "Features",
          value: "5-page marketing website",
          status: "confirmed",
          quotes: ["5-page marketing website"],
          section: "scope",
        },
      ],
      review_items: [
        {
          id: "rev-budget",
          field: "budget",
          field_label: "Budget",
          value: "Rs 50,000",
          quote: "Budget Rs 50,000",
          quote_verified: true,
          status: "confirmed",
          section: "commercials",
        },
        {
          id: "rev-unverified",
          field: "hosting",
          field_label: "Hosting",
          value: "AWS assumed",
          quote: "host on AWS",
          quote_verified: false,
          status: "assumption",
          section: "tech",
        },
      ],
      checklist_confirmed: [{ id: "chk-1", text: "5-page website", quote: "5-page marketing website", checked: false }],
      checklist_to_confirm: [{ id: "chk-2", text: "Confirm revision rounds" }],
      red_flags: [],
      risk_report: {
        items: [
          {
            id: "rsk-1",
            risk_type: "unclear_revision_policy",
            severity: "medium",
            field: "revisions",
            field_label: "Revision Policy",
            title: "Revision policy not mentioned",
            why_important: "Unspecified revisions can extend delivery effort.",
            recommended_action: "Ask client to confirm max included rounds.",
            quotes: [],
          },
        ],
        total: 1,
        critical_count: 0,
        high_count: 0,
        medium_count: 1,
        low_count: 0,
      },
      questions: [
        {
          id: "q-1",
          rank: 1,
          priority: "medium",
          category: "revisions",
          field: "revisions",
          question: "How many revision rounds should we include?",
          why_it_matters: "Prevents endless edits",
        },
      ],
      conflicts: [],
      traceability: [{ req_code: "REQ-01", item_id: "rev-budget", field: "budget", field_label: "Budget" }],
      reply_summary: null,
      normalized_values: [],
    },
    editableBrief: [
      {
        field: "budget",
        label: "Budget",
        value: "Rs 50,000",
        status: "confirmed",
        quotes: ["Budget Rs 50,000"],
        section: "commercials",
      },
      {
        field: "deadline",
        label: "Timeline / Deadline",
        value: "in 2 weeks",
        status: "confirmed",
        quotes: ["in 2 weeks"],
        section: "timeline",
      },
      {
        field: "features",
        label: "Features",
        value: "5-page marketing website",
        status: "confirmed",
        quotes: ["5-page marketing website"],
        section: "scope",
      },
    ],
    editableChecklist: [{ id: "chk-1", text: "5-page website", quote: "5-page marketing website", checked: false }],
    checkedChecklistMap: {},
    editableQuestions: [],
    approvalStatus: "approved",
    approvalHistory: [],
    requirementApprovals: { "REQ-01": "approved" },
    versions: [{ id: "v1", label: "v1 (initial)", timestamp: "2026-12-01T10:05:00.000Z", score: 78, brief: [] }],
    scopeChanges: [
      {
        id: "sc-1",
        checkedAt: "2026-12-10T10:15:00.000Z",
        message: "Please also add a blog page and change timeline to 10 days.",
        baselineVersion: "v1",
        replyMode: "incremental",
        response: {
          summary: "1 modified, 1 added",
          items: [
            {
              id: "sci-mod",
              field: "deadline",
              field_label: "Timeline / Deadline",
              classification: "extra_work",
              change_category: "modified_requirement",
              change_label: "Modified",
              previous_requirement: "in 2 weeks",
              updated_requirement: "10 days",
              quote: "change timeline to 10 days",
              quote_verified: true,
              suggested_timeline_impact: "Shortens delivery window by ~4 days (estimate)",
              suggested_cost_impact: "May require rush priority fee (estimate)",
            },
            {
              id: "sci-add",
              field: "features",
              field_label: "Features",
              classification: "extra_work",
              change_category: "new_requirement",
              change_label: "Added",
              previous_requirement: null,
              updated_requirement: "blog page",
              quote: "add a blog page",
              quote_verified: true,
              suggested_timeline_impact: "May add 1-2 days (estimate)",
              suggested_cost_impact: "May increase effort (estimate)",
            },
          ],
        },
        itemDecisions: {
          "sci-mod": { decision: "approved", updatedAt: "2026-12-10T10:16:00.000Z" },
          "sci-add": { decision: "rejected", updatedAt: "2026-12-10T10:16:30.000Z" },
        },
        decisionLog: [],
      },
    ],
    ...overrides,
  };
}

let passed = 0;
function runTest(name, fn) {
  fn();
  passed += 1;
  console.log(`PASS: ${name}`);
}

runTest("export_import_round_trip", () => {
  const original = makeSampleProject();
  const bundle = storageMod.buildProjectsExportBundle([original]);
  assert.equal(bundle.app, "BriefReady");
  assert.equal(bundle.schema_version, storageMod.EXPORT_SCHEMA_VERSION);
  assert.equal(typeof bundle.exported_at, "string");

  const rawJson = JSON.stringify(bundle);
  const parsed = storageMod.validateAndParseProjectsImport(rawJson, []);
  assert.equal(parsed.ok, true);
  assert.equal(parsed.duplicateIds.length, 0);
  assert.equal(parsed.bundle.projects.length, 1);

  const restored = parsed.bundle.projects[0];
  assert.equal(restored.id, original.id);
  assert.equal(restored.name, original.name);
  assert.equal(restored.requestText, original.requestText);
  assert.equal(restored.scopeChanges[0].replyMode, "incremental");
  assert.equal(restored.scopeChanges[0].itemDecisions["sci-mod"].decision, "approved");
  assert.equal(restored.scopeChanges[0].itemDecisions["sci-add"].decision, "rejected");
});

runTest("malformed_wrong_version_oversized_rejected", () => {
  const existing = [makeSampleProject()];

  const badJson = storageMod.validateAndParseProjectsImport("{not-valid-json", existing);
  assert.equal(badJson.ok, false);
  assert.match(badJson.error, /not valid json/i);

  const wrongApp = storageMod.validateAndParseProjectsImport(
    JSON.stringify({ app: "OtherTool", schema_version: 1, projects: [makeSampleProject()] }),
    existing
  );
  assert.equal(wrongApp.ok, false);

  const wrongVersion = storageMod.validateAndParseProjectsImport(
    JSON.stringify({ app: "BriefReady", schema_version: 99, projects: [makeSampleProject()] }),
    existing
  );
  assert.equal(wrongVersion.ok, false);
  assert.match(wrongVersion.error, /version/i);

  const emptyProjects = storageMod.validateAndParseProjectsImport(
    JSON.stringify({ app: "BriefReady", schema_version: 1, projects: [] }),
    existing
  );
  assert.equal(emptyProjects.ok, false);

  const missingId = storageMod.validateAndParseProjectsImport(
    JSON.stringify({ app: "BriefReady", schema_version: 1, projects: [{ name: "No ID" }] }),
    existing
  );
  assert.equal(missingId.ok, false);

  const oversized = "x".repeat(storageMod.MAX_IMPORT_FILE_BYTES + 10);
  const tooBig = storageMod.validateAndParseProjectsImport(oversized, existing);
  assert.equal(tooBig.ok, false);
  assert.match(tooBig.error, /5 MB/i);
});

runTest("duplicate_project_handling_never_overwrites", () => {
  const existing = [makeSampleProject({ name: "Original Existing Name", requestText: "Keep me untouched" })];
  const incoming = makeSampleProject({ name: "Incoming Overwrite Attempt", requestText: "Different text" });
  const raw = JSON.stringify(storageMod.buildProjectsExportBundle([incoming]));

  const validation = storageMod.validateAndParseProjectsImport(raw, existing);
  assert.equal(validation.ok, true);
  assert.deepEqual(validation.duplicateIds, ["proj-test-1"]);

  // Skip mode keeps existing intact and ignores duplicate
  const skipped = storageMod.mergeImportedProjects(existing, validation.bundle.projects, "skip");
  assert.equal(skipped.importedCount, 0);
  assert.equal(skipped.skippedCount, 1);
  assert.equal(skipped.merged.length, 1);
  assert.equal(skipped.merged[0].requestText, "Keep me untouched");

  // Keep copy keeps existing intact AND adds labeled copy
  const keptBoth = storageMod.mergeImportedProjects(existing, validation.bundle.projects, "keep_copy");
  assert.equal(keptBoth.importedCount, 1);
  assert.equal(keptBoth.merged.length, 2);
  const untouched = keptBoth.merged.find((p) => p.id === "proj-test-1");
  const copy = keptBoth.merged.find((p) => p.id !== "proj-test-1");
  assert.equal(untouched.requestText, "Keep me untouched");
  assert.match(copy.name, /\(Imported copy\)/);
  assert.equal(copy.requestText, "Different text");
});

runTest("storage_unavailable_and_quota_exceeded_safe", () => {
  const nullHealth = storageMod.checkStorageHealth(null);
  assert.equal(nullHealth.available, false);
  assert.match(nullHealth.error, /unavailable/i);

  const throwingStorage = {
    getItem() {
      throw new Error("SecurityError: blocked");
    },
    setItem() {
      const err = new Error("QuotaExceededError: storage full");
      err.name = "QuotaExceededError";
      err.code = 22;
      throw err;
    },
    removeItem() {
      throw new Error("blocked");
    },
  };

  const quotaHealth = storageMod.checkStorageHealth(throwingStorage);
  assert.equal(quotaHealth.available, false);
  assert.match(quotaHealth.error, /quota|full/i);

  const writeRes = storageMod.safeStorageSetItem("k", "v", throwingStorage);
  assert.equal(writeRes.ok, false);
  assert.equal(writeRes.quotaExceeded, true);
  assert.match(writeRes.error, /full/i);

  assert.equal(storageMod.safeStorageGetItem("k", throwingStorage), null);
  assert.doesNotThrow(() => storageMod.safeStorageRemoveItem("k", throwingStorage));
});

runTest("export_bundle_strips_secrets", () => {
  const dirtyProject = makeSampleProject({
    apiKey: "gsk_supersecret",
    GEMINI_API_KEY: "AIzaSecret",
    secretToken: "tok_123",
    nested: { auth_header: "Bearer xyz", safeNote: "ok" },
  });
  const json = JSON.stringify(storageMod.buildProjectsExportBundle([dirtyProject]));
  assert.equal(json.includes("gsk_supersecret"), false);
  assert.equal(json.includes("AIzaSecret"), false);
  assert.equal(json.includes("tok_123"), false);
  assert.equal(json.includes("Bearer xyz"), false);
  assert.equal(json.includes("safeNote"), true);
});

runTest("markdown_export_contains_provider_readiness_history_approvals_estimates_and_verified_quotes_only", () => {
  const proj = makeSampleProject();
  const updatedBrief = apiMod.applyApprovedScopeChanges(proj.editableBrief, proj.scopeChanges);
  const snap = { ...proj.analysis, brief: updatedBrief };
  const md = apiMod.formatBriefAsMarkdown(snap, proj.versions, [], "", {
    projectTitle: proj.name,
    scopeChanges: proj.scopeChanges,
  });

  assert.match(md, /# Acme Portal — Draft Project Brief/);
  assert.match(md, /Provider used:\*\* Groq \(openai\/gpt-oss-20b\)/);
  assert.match(md, /Project Readiness:\*\* \*\*78\/100\*\* \(Clarification recommended\)/);
  assert.match(md, /"Budget Rs 50,000"/);
  assert.equal(md.includes('"host on AWS"'), false, "Unverified quote must NOT appear as client evidence");
  assert.match(md, /Assumption \(quote not verified\)/);
  assert.match(md, /\| MEDIUM \| Revision Policy \|/);
  assert.match(md, /How many revision rounds should we include\?/);
  assert.match(md, /Scope Change History/);
  assert.match(md, /Adds to the original/);
  assert.match(md, /"in 2 weeks" -> "10 days"/);
  assert.match(md, /Approval: \*\*APPROVED\*\* @ 2026-12-10T10:16:00\.000Z/);
  assert.match(md, /Approval: \*\*REJECTED\*\* @ 2026-12-10T10:16:30\.000Z/);
  assert.match(md, /estimate/i);

  // Basic mode labeling check
  const basicSnap = {
    ...snap,
    verification: { ...snap.verification, provider: "basic", model_name: null },
  };
  const basicMd = apiMod.formatBriefAsMarkdown(basicSnap, [], [], "", { projectTitle: "BasicProj" });
  assert.match(basicMd, /Basic mode: lower accuracy/);
});

runTest("approved_scope_change_updates_brief_while_rejected_does_not", () => {
  const proj = makeSampleProject();
  const updated = apiMod.applyApprovedScopeChanges(proj.editableBrief, proj.scopeChanges);
  const deadline = updated.find((f) => f.field === "deadline");
  const features = updated.find((f) => f.field === "features");

  assert.equal(deadline.value, "10 days");
  assert.equal(deadline.approved_change, true);
  assert.equal(features.value, "5-page marketing website", "Rejected blog addition must NOT alter working brief");
});

runTest("readiness_recalculates_after_approved_scope_change_and_keeps_questions_high_first", () => {
  const baseReadiness = {
    score: 65,
    max_score: 100,
    grade_label: "Clarification recommended",
    formula_summary: "9 core fields",
    penalties: [],
    breakdown: [
      { field: "project_type", label: "Project type", weight: 12, earned: 12, status: "confirmed" },
      { field: "budget", label: "Budget", weight: 10, earned: 0, status: "missing" },
      { field: "deadline", label: "Deadline", weight: 15, earned: 15, status: "confirmed" },
    ],
  };
  const briefWithApprovedBudget = [
    { field: "project_type", label: "Project type", value: "website", status: "confirmed", quotes: ["website"] },
    { field: "budget", label: "Budget", value: "$1,500", status: "confirmed", quotes: ["$1,500"], approved_change: true },
    { field: "deadline", label: "Deadline", value: "20 December", status: "confirmed", quotes: ["20 December"] },
  ];
  const updated = apiMod.computeEffectiveReadiness(baseReadiness, briefWithApprovedBudget);
  assert.equal(updated.score, 37);
  assert.equal(updated.breakdown.find((b) => b.field === "budget").earned, 10);
  assert.equal(updated.grade_label, "Significant details unresolved");

  const proj = makeSampleProject();
  const snap = {
    ...proj.analysis,
    questions: [
      { id: "q-h", rank: 1, priority: "high", field: "pages_or_scope", question: "How many pages?" },
      { id: "q-l", rank: 2, priority: "low", field: "revisions", question: "How many revisions?" },
    ],
  };
  const md = apiMod.formatBriefAsMarkdown(snap, [], [], "", { projectTitle: "OrderProj" });
  assert.ok(md.indexOf("**[HIGH]** How many pages?") < md.indexOf("**[LOW]** How many revisions?"));
});

runTest("stage6_corrupted_storage_does_not_crash_export_import", () => {
  const brokenStore = {
    getItem() {
      return "{corrupted-json-not-valid";
    },
    setItem() {
      throw new Error("SecurityError: storage disabled");
    },
    removeItem() {},
  };
  const health = storageMod.checkStorageHealth(brokenStore);
  assert.equal(health.available, false);
  const raw = storageMod.safeStorageGetItem("briefready-workspaces-v1", brokenStore);
  assert.equal(raw, "{corrupted-json-not-valid");
  const parsed = storageMod.validateAndParseProjectsImport(raw, []);
  assert.equal(parsed.ok, false);
});

runTest("stage6_copy_all_questions_and_markdown_keep_high_priority_first", () => {
  const proj = makeSampleProject();
  const snap = {
    ...proj.analysis,
    questions: [
      { id: "q-1", rank: 1, priority: "high", field: "pages_or_scope", question: "How many pages?" },
      { id: "q-2", rank: 2, priority: "medium", field: "budget", question: "What is the budget?" },
      { id: "q-3", rank: 3, priority: "low", field: "revisions", question: "How many revision rounds?" },
    ],
    question_template_parts: {
      formal_email: { intro: "Hi,\n\n", outro: "\n\nBest,", item_separator: ". ", empty_text: "None" },
      short_chat: { intro: "Quick:\n\n", outro: "", item_separator: ") ", empty_text: "None" },
      numbered_list: { intro: "Questions:\n\n", outro: "", item_separator: ". ", empty_text: "None" },
    },
  };
  const txt = apiMod.formatQuestionsAsText(snap, "numbered_list", snap.questions, true);
  assert.ok(txt.indexOf("How many pages?") < txt.indexOf("What is the budget?"));
  assert.ok(txt.indexOf("What is the budget?") < txt.indexOf("How many revision rounds?"));
});

runTest("stage6_approval_request_message_includes_estimate_label", () => {
  const msg = apiMod.buildApprovalRequestMessage({
    id: "scp-1",
    field: "features",
    field_label: "Features",
    classification: "new_item",
    change_category: "new_requirement",
    change_label: "Added",
    quote: "add a blog",
    suggested_response: "Add blog?",
  });
  assert.match(msg, /add a blog/);
  assert.match(msg, /\(estimate\)/i);
});

runTest("stage6_six_sample_presets_match_required_labels", () => {
  const labels = apiMod.SAMPLE_PRESETS.map((p) => p.label);
  assert.deepEqual(labels, [
    "Clear requirements",
    "Missing budget",
    "Vague requirements",
    "Contradictory requirements",
    "Scope-creep reply",
    "No-change reply",
  ]);
  assert.ok(apiMod.SAMPLE_PRESETS[4].scopeReply);
  assert.ok(apiMod.SAMPLE_PRESETS[5].scopeReply);
});

runTest("round3_fix_portfolio_page_scope_and_traceability_history", () => {
  const baseBrief = [
    { field: "project_type", label: "Deliverable / Project type", value: "portfolio website", status: "confirmed", quotes: ["portfolio website"] },
    { field: "pages_or_scope", label: "Pages / Screens / Size", value: "Home, About, Projects and Contact pages", status: "confirmed", quotes: ["Home, About, Projects and Contact pages"] },
    { field: "deadline", label: "Deadline", value: "Deadline: 20 days", status: "confirmed", quotes: ["Deadline: 20 days"] },
    { field: "budget", label: "Budget", value: "$1,000", status: "confirmed", quotes: ["$1,000"] },
  ];
  const baseTraceability = [
    {
      id: "tr-1", req_code: "REQ-001", item_id: "req-1", field: "project_type", field_label: "Project Type",
      original_sentence: "Build a portfolio website", extracted_requirement: "Project type: website",
      classification: "confirmed", supporting_evidence: "portfolio website", source: "request",
      span_start: 8, span_end: 25, verification_status: "verified_quote", user_review_status: "verified_auto",
      final_decision: "portfolio website", rationale: "Explicit",
    },
    {
      id: "tr-2", req_code: "REQ-002", item_id: "req-2", field: "pages_or_scope", field_label: "Pages / Scope",
      original_sentence: "with Home, About, Projects and Contact pages.", extracted_requirement: "Named pages",
      classification: "confirmed", supporting_evidence: "Home, About, Projects and Contact pages", source: "request",
      span_start: 31, span_end: 70, verification_status: "verified_quote", user_review_status: "verified_auto",
      final_decision: "Home, About, Projects and Contact pages", rationale: "Explicit",
    },
    {
      id: "tr-3", req_code: "REQ-003", item_id: "req-3", field: "deadline", field_label: "Deadline",
      original_sentence: "Deadline: 20 days.", extracted_requirement: "Explicit deadline",
      classification: "confirmed", supporting_evidence: "Deadline: 20 days", source: "request",
      span_start: 72, span_end: 89, verification_status: "verified_quote", user_review_status: "verified_auto",
      final_decision: "Deadline: 20 days", rationale: "Explicit",
    },
  ];
  const scopeHistory = [
    {
      id: "sc-1",
      checkedAt: "2026-12-14T10:00:00Z",
      message: "Add Blog page, add user login system, change deadline 20 -> 15 days, remove Contact page.",
      baselineVersion: "v1",
      replyMode: "incremental",
      response: {
        normalized_message: "Add Blog page, add user login system, change deadline 20 -> 15 days, remove Contact page.",
        reply_mode: "incremental",
        in_scope_count: 1,
        new_item_count: 2,
        changes_existing_count: 1,
        removed_count: 1,
        unclear_count: 0,
        scope_expansion_detected: true,
        suggested_reply: "",
        items: [
          {
            id: "scp-blog", requirement_id: "REQ-NEW-001", field: "pages_or_scope", field_label: "Pages / Screens / Size",
            classification: "new_item", change_category: "new_requirement", change_label: "Added",
            quote: "Blog page", quote_verified: true, previous_requirement: null, updated_requirement: "Blog page",
            suggested_response: "Add Blog page?",
          },
          {
            id: "scp-login", requirement_id: "REQ-NEW-002", field: "features", field_label: "Features",
            classification: "new_item", change_category: "new_requirement", change_label: "Added",
            quote: "user login system", quote_verified: true, previous_requirement: null, updated_requirement: "user login system",
            suggested_response: "Add user login?",
          },
          {
            id: "scp-dl", requirement_id: "REQ-003", field: "deadline", field_label: "Deadline",
            classification: "changes_existing", change_category: "modified_requirement", change_label: "Modified",
            quote: "15 days", quote_verified: true, previous_requirement: "Deadline: 20 days", updated_requirement: "15 days",
            suggested_response: "Update deadline?",
          },
          {
            id: "scp-rem", requirement_id: "REQ-002", field: "pages_or_scope", field_label: "Pages / Screens / Size",
            classification: "unclear", change_category: "removed_requirement", change_label: "Removed",
            quote: "Contact page", quote_verified: true,
            related_existing_value: "Home, About, Projects and Contact pages",
            previous_requirement: "Contact page", updated_requirement: null,
            change_reason: 'Client requested removal in reply ("Contact page")',
            suggested_response: "Remove Contact page?",
          },
        ],
      },
      itemDecisions: {
        "scp-blog": { decision: "approved", updatedAt: "2026-12-14T10:01:00Z" },
        "scp-login": { decision: "pending", updatedAt: "2026-12-14T10:00:00Z" },
        "scp-dl": { decision: "approved", updatedAt: "2026-12-14T10:01:30Z" },
        "scp-rem": { decision: "approved", updatedAt: "2026-12-14T10:02:00Z" },
      },
    },
  ];

  const effective = apiMod.applyApprovedScopeChanges(baseBrief, scopeHistory);
  const pagesBf = effective.find((f) => f.field === "pages_or_scope");
  const dlBf = effective.find((f) => f.field === "deadline");
  const featBf = effective.find((f) => f.field === "features");
  assert.ok(pagesBf.value.includes("Blog page"), "Approved Blog page added");
  assert.ok(pagesBf.value.includes("Home") && pagesBf.value.includes("Projects"), "Other pages preserved");
  assert.ok(!/contact/i.test(pagesBf.value), "Approved Contact page removed");
  assert.equal(dlBf.value, "15 days");
  assert.equal(featBf, undefined, "Pending user login system MUST NOT be in working brief");

  const effTr = apiMod.applyScopeChangesToTraceability(baseTraceability, scopeHistory);
  const remTr = effTr.find((e) => e.item_id === "scp-rem");
  const loginTr = effTr.find((e) => e.item_id === "scp-login");
  assert.ok(remTr, "Removed Contact page preserved in traceability history");
  assert.match(remTr.original_sentence, /Home, About, Projects and Contact pages/);
  assert.match(remTr.final_decision, /Client requested removal/);
  assert.equal(loginTr.classification, "unclear");
  assert.equal(loginTr.user_review_status, "pending_review");
});

runTest("general_consecutive_replies_replacement_and_partial_approvals", () => {
  const baseBrief = [
    { field: "project_type", label: "Project type", value: "SaaS web app", status: "confirmed", quotes: ["SaaS web app"] },
    { field: "pages_or_scope", label: "Deliverables & scope", value: "Home, About, Projects, and Contact pages", status: "confirmed", quotes: ["Home, About, Projects, and Contact pages"] },
    { field: "platform_or_stack", label: "Platform / stack", value: "WordPress", status: "confirmed", quotes: ["WordPress"] },
    { field: "integrations", label: "Integrations", value: "HubSpot", status: "confirmed", quotes: ["HubSpot"] },
    { field: "budget", label: "Budget", value: "$1,000", status: "confirmed", quotes: ["$1,000"] },
  ];
  const scopeHistory = [
    // Newest first (reversed internally to apply chronologically)
    {
      id: "sc-2",
      checkedAt: "2026-12-15T11:00:00Z",
      message: "Move budget to $1,500 and add Pricing page",
      baselineVersion: "v1",
      replyMode: "incremental",
      response: {
        normalized_message: "Move budget to $1,500 and add Pricing page",
        reply_mode: "incremental",
        in_scope_count: 0, new_item_count: 1, changes_existing_count: 1, removed_count: 0, unclear_count: 0,
        scope_expansion_detected: true, suggested_reply: "",
        items: [
          {
            id: "s2-bud", requirement_id: "REQ-005", field: "budget", field_label: "Budget",
            classification: "changes_existing", change_category: "modified_requirement", change_label: "Modified",
            quote: "$1,500", quote_verified: true, previous_requirement: "$1,000", updated_requirement: "$1,500",
            suggested_response: "Update budget?",
          },
          {
            id: "s2-prc", requirement_id: "REQ-NEW-002", field: "pages_or_scope", field_label: "Deliverables & scope",
            classification: "new_item", change_category: "new_requirement", change_label: "Added",
            quote: "Pricing page", quote_verified: true, previous_requirement: null, updated_requirement: "Pricing page",
            suggested_response: "Add Pricing page?",
          },
        ],
      },
      itemDecisions: {
        "s2-bud": { decision: "approved", updatedAt: "2026-12-15T11:01:00Z" },
        "s2-prc": { decision: "pending", updatedAt: "2026-12-15T11:00:00Z" },
      },
    },
    {
      id: "sc-1",
      checkedAt: "2026-12-15T10:00:00Z",
      message: "Switch WordPress to React, replace HubSpot with Calendly",
      baselineVersion: "v1",
      replyMode: "incremental",
      response: {
        normalized_message: "Switch WordPress to React, replace HubSpot with Calendly",
        reply_mode: "incremental",
        in_scope_count: 0, new_item_count: 1, changes_existing_count: 2, removed_count: 1, unclear_count: 0,
        scope_expansion_detected: true, suggested_reply: "",
        items: [
          {
            id: "s1-plat", requirement_id: "REQ-003", field: "platform_or_stack", field_label: "Platform / stack",
            classification: "changes_existing", change_category: "modified_requirement", change_label: "Modified",
            quote: "React", quote_verified: true, previous_requirement: "WordPress", updated_requirement: "React",
            suggested_response: "Switch platform?",
          },
          {
            id: "s1-rem-int", requirement_id: "REQ-004", field: "integrations", field_label: "Integrations",
            classification: "changes_existing", change_category: "removed_requirement", change_label: "Removed",
            quote: "HubSpot", quote_verified: true, previous_requirement: "HubSpot", updated_requirement: null,
            change_reason: "Client swapped HubSpot for Calendly", suggested_response: "Remove HubSpot?",
          },
          {
            id: "s1-add-int", requirement_id: "REQ-NEW-001", field: "integrations", field_label: "Integrations",
            classification: "new_item", change_category: "new_requirement", change_label: "Added",
            quote: "Calendly", quote_verified: true, previous_requirement: null, updated_requirement: "Calendly",
            suggested_response: "Add Calendly?",
          },
        ],
      },
      itemDecisions: {
        "s1-plat": { decision: "approved", updatedAt: "2026-12-15T10:01:00Z" },
        "s1-rem-int": { decision: "approved", updatedAt: "2026-12-15T10:01:00Z" },
        "s1-add-int": { decision: "approved", updatedAt: "2026-12-15T10:01:00Z" },
      },
    },
  ];

  const eff = apiMod.applyApprovedScopeChanges(baseBrief, scopeHistory);
  assert.equal(eff.find((f) => f.field === "platform_or_stack").value, "React");
  assert.equal(eff.find((f) => f.field === "integrations").value, "Calendly");
  assert.equal(eff.find((f) => f.field === "budget").value, "$1,500");
  assert.ok(!eff.find((f) => f.field === "pages_or_scope").value.includes("Pricing"), "Pending Pricing page must not apply");
  assert.equal(eff.find((f) => f.field === "project_type").value, "SaaS web app");
});

console.log(`\nALL FRONTEND UNIT TESTS PASSED: ${passed}/${passed}`);
