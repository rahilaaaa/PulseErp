# Decisions, risks and approval

## Proposed scope

| Class | Included work | Boundary |
|---|---|---|
| A · Presentation | Compact task identity and actions, two-column Overview, five authorized destinations, responsive lists, dialogs, drawers, checklist and viewers | Existing Pulse theme and shell |
| B · Frontend structure | Split the intermediate page, matched submission route, URL state, scoped hooks, request cancellation, targeted refresh, focus and preview cleanup | Existing React, TypeScript, React Router and Axios. No dependency purchase or installation |
| C · Required backend | Summary and eligibility, authorized people search, atomic edit command, paged projections, bounded activity merge and typed event details | Existing plugin, grant resolution, private file validation and business workflow. Additive endpoints |
| D · Separate approval | Threaded replies, mentions, comment editing, deletion or moderation, review attachments, new audit metadata, new notifications, new grants, models or expanded directory visibility | Exclude from the ten phases. Catalog entries alone do not implement a feature |

The latest brief requests a planning checkpoint. The earlier explicit choice to keep scanning removed governs this working tree. Exclude scan states and related scenarios. The pre-existing 0011 migration is independent of the workspace. No schema migration is needed to start or deliver the proposed design. A measured index change would require separate review.

The [reference demo](https://pulse-task-workspace-rmk24.funnyprimrose64.chatgpt.site) reached an account chooser. The screenshots show the earlier Pulse UI. Exact reference interactions, density and responsive behavior could not be observed. Use the proposed layouts as the acceptance baseline unless a later reference review changes the brief.

## Risks and controls

| Risk | Early signal | Control and fallback |
|---|---|---|
| Unauthorized data in summaries, filters or cached views | Restricted filename, count or actor after company switch | Scope before projection and invalidate on identity changes. Disable the affected surface immediately |
| Losing review-only access | Reviewer can open queue but hits task route denial | Keep the queue's original detail and decision path. Link to workspace only with task access |
| People picker grants unintended directory access | Candidate names returned without member/project read | Keep existing project read plus members.view. A broader picker requires approval. Retain existing write APIs |
| Partial or stale edit | Changed title survives failed reassignment, duplicate notifications | Require one locked command, stale rejection and after-commit delivery. Restore prior compatible UI if the command fails acceptance |
| Draft data loss or unknown write outcome | Refresh after successful write shows an error or duplicates | Separate mutation success from read failure, keep unsaved input, reconcile state and prevent repeat sends |
| False historical claims | Policy override labeled task creation, missing values displayed as changes | Use source-specific allowlists and omit unavailable fields. Keep audit immutable |
| Heavy lists and permission queries | Rising SQL count or memory with history size | Limit first, batch related reads, inspect plans, revert regressions independently |
| Preview behind modal | File opens but cannot receive focus | Use nested native dialogs and test keyboard return |
| Incomplete rollback | Removed endpoint required by prior frontend | Maintain legacy contracts. Release compatible API first, then views. Revert frontend first and keep additive APIs until consumers are verified |

## Approval and rollout

Approve the ten-phase A–C scope as one product decision. No role or authorization change is required. Keep D excluded unless requested separately. Track the remaining reference uncertainty in visual acceptance. Establish a named, tested fallback revision before switching traffic. The current uncommitted intermediate page has not passed acceptance.

In QA compare task visibility, action outcomes, page latency, endpoint errors, denied responses, conflicts and duplicate side effects against the baseline. Use aggregate counts and timings without logging evidence content or comment text. A cross-company disclosure, broken review access, partial write or wrong transition blocks rollout. Restore the prior compatible application build and reconcile committed state through authorized reads. Never reverse real user submissions, comments or audit events as a UI rollback.

Planning ends here. Implementation, production access, publishing and deployment require their own applicable authorization.
