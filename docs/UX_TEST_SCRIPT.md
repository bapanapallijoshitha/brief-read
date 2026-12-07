# BriefReady Usability Test Script & Heuristic Review

## Test Protocol (5 Tasks, 3–5 Participants)

Ask each participant to think aloud on a mobile (375 px) or desktop (1366 px) screen without coaching:

1. **Task 1 — Analyse & spot gaps:** Paste (or select) *"Build a modern website quickly"* (`Vague request`) and identify what is confirmed vs missing or unclear.
2. **Task 2 — Send client questions:** Copy the client questions in the fewest clicks possible, then verify what was copied.
3. **Task 3 — Fix a label:** Locate *"modern"* (or an unclear item) in **Review**, inspect *"Why this label?"*, and mark it as confirmed.
4. **Task 4 — Add a client reply:** Paste *"5 pages, we will send the text and photos, need it live by 20 December"* in the reply box, update the brief, and report what changed.
5. **Task 5 — Verify data storage & privacy:** Find where drafts are stored and explain what happens when *"Do not send to AI"* is off vs on.

### Recorded Results Template (for Live Moderated Sessions)

| Participant | Device | T1 Analyse | T2 Copy (clicks / time) | T3 Fix label | T4 Reply diff | T5 Storage | Top Confusion Point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1 | — | Pending live session | — | — | — | — | — |
| P2 | — | Pending live session | — | — | — | — | — |
| P3 | — | Pending live session | — | — | — | — | — |

*(Automated instrumented checks via `scripts/pw_smoke.mjs` verified Time-to-First-Result, 1-click Copy Questions, CLS < 0.1, zero console errors, keyboard navigation, and 0 serious/critical Axe issues; live moderated sessions with 3 human participants remain to be filled in above.)*

---

## Nielsen 10 Usability Heuristics Review & Fixes Applied

| # | Heuristic | Finding in Before UI (`before-1366-light.png` / `before-375-light.png`) | Action Taken |
| --- | --- | --- | --- |
| 1 | Visibility of system status | Score (`32 / 100`) overshadowed the actionable summary; step state was implicit. | Added 4-step indicator (`1 Paste → 2 Review → 3 Send questions → 4 Add reply`), meaning-first headline, dynamic **Next step** bar, skeleton + progress bar. |
| 2 | Match between system & real world | Jargon like *"quote gate"* and *"deterministic rule engine"* appeared in UI. | Replaced with plain copy (*"Every point is checked against your client's words"*, *"Basic mode (no AI)"*) documented in `docs/CONTENT_GUIDE.md`. |
| 3 | User control & freedom | No Undo on Clear all data or removed questions; unclear what stayed saved. | Added Undo toasts on question removal, item dismissal, and *Clear all data*, plus quiet *"Draft saved in this browser only"*. |
| 4 | Consistency & standards | Two identical *"Copy questions to send"* primary buttons appeared simultaneously in Results Header and Questions tab. | Consolidated to one primary *"Copy questions to send"* per viewport region (desktop preview vs mobile sticky bottom bar). |
| 5 | Error prevention | Self-corrections (*"No login. Wait—user accounts"*) and conflicts (*"single-page"* vs *"5 pages"*) looked Confirmed green. | Added self-correction `superseded` state, `needs_check` dashed amber styling, brief exclusion, and readiness penalty deduction. |
| 6 | Recognition rather than recall | Questions looked like editable raw textareas with 9 items shown at once. | Made questions readable prose with on-demand Edit, `"Why we ask"` quote link, impact icons, and default top-5 cap + `Show N more`. |
| 7 | Flexibility & efficiency | Desktop scrolled away original request when reading long Review lists. | Sticky left column keeps request & highlights beside results; hover/focus bidirectionally links quotes and cards. |
| 8 | Aesthetic & minimalist design | 3 stacked chrome banners above input delayed the core textarea. | Collapsed header to 1 line with Privacy & Help popovers, examples inside empty state only, and at most 1 dismissible notice. |
| 9 | Recover from errors | Generic error strings without next step or error code copy. | Structured blameless errors (what, why, Retry, Copy error code, never echoing pasted text). |
| 10 | Help & documentation | No guided tour or quick legend explanation for new users. | Added 3-step keyboard-accessible Tour dialog, Help popover with shortcuts + legend, and collapsible plain legend. |
