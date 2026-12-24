# Frontend component architecture

[B] Keep the existing React Router route and feature boundaries. Paths below are relative to frontend/src/features/project-management unless prefixed with src/. [NF] TanStack Query was absent from frontend/package.json and frontend/src. Use the current Axios client and React hooks. No dependency installation is needed.

## Proposed tree

```text
pages/TaskDetailsPage.tsx                 existing route adapter
pages/SubmissionDetailsPage.tsx           new route adapter
task-workspace/
  Workspace.tsx                          header, tabs, dialog owner
    WorkspaceHeader.tsx                  PageHeader, status, action menu
    Overview.tsx                         metadata and bounded previews
    Submissions.tsx                       version rows
    Reviews.tsx                           decisions and ReviewDrawer
    Comments.tsx                          discussion window
    Activity.tsx                          timeline and ActivityDrawer
  HistoryToolbar.tsx                     URL filters, paging, result state
  DetailDrawer.tsx                       accessible side panel
  EditTaskDialog.tsx                     dirty fields, single save
  MemberPicker.tsx                       authorized candidate search
  PolicyDialog.tsx                       explicit override
  SubmitWorkDialog.tsx                   draft editor and progress
  Requirements.tsx                       snapshot checklist
  ReviewDialog.tsx                       shared with Task Reviews
  CommentDialog.tsx                      composer and local file previews
  useWorkspace.ts                        identity, summary and refresh
  useHistoryPage.ts                      cancellation and URL state
  workspace.css                          feature layer only
```

[A] Reuse src/app/layouts/WorkspaceShell, src/shared/components/PageHeader, FormDialog, ModalFrame, ConfirmDialog, existing pm-status styles, native controls and existing shell icons. Use one h1 and lower-level section headings. In src/app/App.tsx place the new page next to the guarded task route. Keep src/app/navigation/access.ts and sidebar destinations intact. pages/TaskReviewsPage.tsx can share ReviewDialog while retaining its own queue selection and detail loading.

[B] Extend api.ts with typed, signal-aware reads and the edit command. Extend types.ts with WorkspaceSummary, WorkspaceActions, SubmissionRow, ReviewRow, CommentRow, ActivityRow, ActivityDetail, Page and CursorWindow. Keep redacted optional properties absent. Distinguish missing permission from a permitted null or zero. Model selected overlays as a discriminated union with target identifiers. Keep unsaved text local to the mounted form. No role selection, global task store or hardcoded employee data.

## State ownership

| Owner | Inputs and responsibilities |
|---|---|
| Route adapter | Parse UUID and positive version record ID. Read company, user and permission context. Block until access resolves. Remount on identity or grant changes |
| Workspace | Load summary, gate tabs and actions, provide refresh and conflict handling. The header uses server hints intersected with effective grants |
| History hook | Own tab-specific URL filters, active request, current result and anchor. Keep one bounded comment/activity window plus adjacent pages |
| Dialog | Own dirty values, pending operations, field errors and explicit dismissal. Preserve user input on recoverable errors and clear it on access loss |
| Submission page | Load matched task and submission, reuse evidence and decision components. Back restores the permitted origin only |
| API client | Reuse shared Axios auth, company context, error mapping and upload callbacks. Abort GETs on unmount. Treat an interrupted write as unknown until reconciled |

## Interaction and styling

- [V] src/shared/components/ModalFrame.tsx:20 opens a native modal. components/EvidenceActions.tsx currently portals the preview into document.body. [I] A body overlay can sit behind an active modal. [R] Move the preview into a nested native dialog using ModalFrame. Keep the existing type allowlist, comment-specific blob loader, filename handling and cleanup. Verify Escape closes a single layer.
- [A] Use src/app/styles/theme.css semantic surface, foreground, border, primary, error, spacing, radius and typography roles. Inter for UI, mono for codes. Follow [frontend guide](../../design-system/FRONTEND_GUIDE.md) and existing @layer features. Use erp-button variants, shared focus outlines, reduced motion, forced colors and text cues. Avoid global selectors.
- [A] Use responsive workspace container queries, compact row padding and a single surface per content group. At 1366 × 768 the first viewport should show task identity, actions, tabs, description and people without a permanent form. Keep mobile footer controls above the virtual keyboard.
- [B] Use keyboard-accessible links for navigable tabs. Give every dialog a heading, reachable close control, first-error focus and focus return. Support keyboard picker movement and Escape. Announce loading and validation through live regions. Skeletons reserve only authorized content. Retry belongs to the failed region. Revoke blob URLs on preview close, file replacement, removal, and identity change.
