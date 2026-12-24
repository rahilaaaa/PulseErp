# Risk and approval gates

[Plan](IMPLEMENTATION_PLAN.md) · [Testing](TESTING_AND_ACCEPTANCE_PLAN.md) · [Session state](PROGRESS.md)

## Authorization

**Current boundary** — the user approved implementation starting at Phase 1 on 22 December 2026. The original Phase 0 stop has been satisfied. Approval covers local frontend presentation, documentation, and safe verification.

**After explicit overall approval** — proceed autonomously through the approved reversible frontend work. The agent owns implementation choices within the design contracts, progress, debugging, visual regression fixes caused by its changes, tests, browser checks, handoff and final evidence. Do not request routine phase approvals. Do not include parallel edits in redesign changes. The current no-commit and no-push instruction remains until superseded. Local progress can be recorded without Git operations.

**Seek a separate decision only when needed** for a security-sensitive change, business logic or permission change, database or API contract change, major architecture departure, significant new dependency, destructive or irreversible operation, removal of existing functionality, critical blocker or remote Git operation. Never infer authority to run migrations, change application configuration, use live customer data or make real payments from a visual redesign approval. If an environment permission is required, explain the exact operation and use the narrowest available path.

For an exception, document the trigger, why visual-only options failed, alternatives including keeping the existing behavior, risk, proposed scope, test and recovery plan, and the specific decision. Pause that part and continue independent authorized work. No exception is currently proposed.

## Invariants

- Keep Django REST Framework, controllers, services, repositories, plugin discovery and SDK contracts intact. Retain the React app → features → shared direction, existing dashboard embedding, provider order, keys, route guards, company session handling, HTTP client, endpoints and payloads.
- Preserve authentication, memberships, tenant isolation, effective permissions, module installation and availability, form validation, real-time notifications, billing, review and submission policy behavior. No role guesses, CSS-only authorization, default granting, new requests for visual counts or changing restricted state to an empty success.
- No public URLs, previews, client-side permission substitutes, copied tokens, raw private evidence or identifiable production screenshots. Use synthetic fixtures in an authorized disposable test environment. Keep integration internals and callback sequencing unchanged.

## Risk register

| Exposure | Mitigation and stop signal | Recovery |
|---|---|---|
| Concurrent edits and branch confusion | Match worktree, HEAD, live routes, local status and source before each slice. Another worktree already owns feat/ui-redesign. New authorization work arrived during planning. Stop an overlapping edit if ownership is unclear | Re-read only changed files, reconcile the plan to current behavior and isolate own hunks. Never reset, stash, clean or overwrite unrelated files |
| Token inversion or CSS specificity | Introduce compatibility pairs first. Compare exact computed colors in production and dev. Check mixed mode, aliases, active states and focus before activation | Restore affected alias and prior CSS ownership. Keep public switch inactive until verified |
| Authorization or tenant regression | Use the existing filtered link data and guards. Compare visible items, direct URL results, action controls and request sets across grants and company changes | Any new data exposure blocks acceptance. Restore presentation around the original gate and report a separate policy issue if it predates the change |
| Provider or navigation remount | Exercise toggling while a draft, feed, selection or filter is active. Preserve module refresh events and permission-driven keys | Undo only layout remount or key changes. Confirm no duplicate requests, events or stale company data |
| Hidden or misleading controls | Test drawer, menu, dialogs, tab lists and dense tables at zoom with long names and keyboard. Keep destructive action consequences visible | Fall back to original interaction shell with shared styles until focus and cancellation meet the contract |
| SSO or checkout disruption | Preserve widget mount point, focus handoff, validation, busy locks and callbacks. Test provider flows only in authorized test mode | Keep provider container and current dialog behavior if a native overlay conflicts. Any integration or payment logic change requires separate review |
| HRMS or project workflow loss | Verify linked records, scope, lifecycle, reviewer selection, file scan and authorized download states. Compare exact disabled/hidden outcomes and payloads | Restore original feature component bindings. Block release on changed policy enforcement or accidental mutation |
| Missing browser, data or fonts | Separate source checks from rendered evidence. Record unsupported states as open. Prefer existing tools, licensed local assets and synthetic fixtures | Continue independent slices. Escalate only when required evidence or an approved asset cannot be obtained safely |
| Untested regressions masked by old warnings | Re-baseline each slice in the actual worktree. Compare warning identity and observed behavior, not totals alone | Fix redesign regressions locally. Log unrelated defects without changing them. Repeat failing checks after rollback |

No backend or schema change is needed for the design. A future request for server-synced theme, tenant custom branding or altered access would require its own rationale and approval. Device-local appearance and existing server decisions meet the current scope.
