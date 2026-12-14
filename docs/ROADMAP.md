# BriefReady Product Roadmap

## Delivered in Round 3 (Current State)

1. **Smart Requirement Intelligence:** Code-verified quotes ignoring model `verified` flags, strict fuzzy matching (never `Confirmed`), `Assumption` downgrade with `"quote not verified"`, currency/date normalization without guessing, stable requirement IDs, and deterministic Basic mode.
2. **Risk & Clarification Engine:** Risk detection across missing info, vague wording, conflicts, and revisions (4 states); collapsible Medium/Low risks; side-by-side conflicts; High-first question ranking; Project Readiness (`0–100`) with recalculation.
3. **Scope Change Management:** Baseline locking, `"Adds to the original"` vs `"Replaces the full scope"`, `Added`/`Modified`/`Removed`/`Unchanged` diffs with `"estimate"` impact notes, `Pending`/`Approved`/`Rejected` persistence, brief updates on approval, change history, and `"Copy approval request"`.
4. **Backup, Export & Polish:** Schema-versioned JSON backup/import, storage quota/corruption resilience, Markdown + Print-to-PDF exports, `Analyse -> Clarify -> Track changes` stepper, 6 one-click samples, accessible toasts, system light/dark theme, and 0 horizontal scroll (`360–1280px`).

## Realistic Future Phases

### Phase 1 — Validation & Real-World Usability
- Complete moderated usability walkthroughs (3–5 participants using `docs/UX_TEST_SCRIPT.md`) and incorporate copy/layout refinements.
- Expand benchmark evaluation sets for multi-deliverable agency RFPs and multi-turn email threads.

### Phase 2 — Freelancer Workflow Extensions
- Custom workspace templates (e.g., Web App, Mobile App, Brand Design, Copywriting) with editable default checklists and revision-policy presets.
- Optional export adapters (e.g., structured JSON/CSV task import for project trackers) without adding server-side storage.

### Phase 3 — Opt-In Collaboration & Localization
- **Optional Cloud Sync (Opt-in):** Encrypted user-controlled sync across devices for freelancers who want multi-device backup while keeping browser-only mode as the zero-account default.
- **Wider Language Support:** Expand deterministic rules and date/currency normalizers beyond English + basic Telugu/Hindi cues to additional regional and international languages.

## Deliberately Dropped / Deferred Items

| Item | Decision | Reason |
| :--- | :--- | :--- |
| **Shareable client links** | Dropped | Would require server-side database persistence, auth/token management, and data retention—conflicting with BriefReady's zero-database privacy design. |
| **Voice input** | Dropped | Adds browser permission/audio complexity and transcription error risks outside core text intake reliability. |
| **Generated server/binary PDF export** | Dropped | Replaced by clean Print-to-PDF (`@media print` hiding toasts/controls) plus full Markdown (`.md`) export, avoiding heavy headless/PDF runtime dependencies. |
| **Radix UI / State-management refactor** | Skipped | Existing accessible custom UI primitives (`components/ui/index.tsx`) and React state + `localStorage` already pass keyboard, ARIA, and reload persistence checks without adding bundle weight. |
| **Optional cloud sync** | Deferred to Phase 3 | Kept browser-only with JSON export/import backup to preserve zero-account, zero-DB operation in Round 3. |
| **Wider language support** | Deferred to Phase 3 | Focused Round 3 on honest handling (exact quotes, no silent translation, low-confidence notice) for mixed English + Telugu/Hindi. |
