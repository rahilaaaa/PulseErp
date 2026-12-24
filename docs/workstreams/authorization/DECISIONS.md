# Authorization decisions

Carry these approved decisions forward; reconsider only with evidence of a defect or an explicit change request. Detailed rationale: `docs/audits/phase4-billing-company-authorization-plan.md` and `phase4-core-authorization-implementation.md`.

| Decision | Rule |
|---|---|
| Billing | `billing.view` authorizes reads; `billing.manage` authorizes mutation. Central effective permissions and owner bypass apply. No runtime role-name fallback. |
| Compatibility | Register both billing permissions; add them to protected `company-admin` roles; transition only existing legacy ADMIN memberships through a dedicated role. Do not widen shared roles. |
| Legacy role | `legacy-billing-administrators` is reserved. Migration 0007 creates it and refuses a pre-existing slug collision; description match is not ownership proof. |
| Company Details | Full profile GET needs `company.settings.view`; PATCH needs `company.settings.update` and returns minimal identity to an update-only caller. |
| Protected roles | `is_protected` blocks editing, permission replacement, deletion and ordinary membership changes. Non-protected system roles may be renamed and edited; all system roles resist deletion. |
| Delegation | A user-initiated grant requires an actor and permits only permissions the actor effectively holds. Owner bypass, tenant checks, protected-role rules and self-assignment restriction remain. Removal/demotion is allowed. Trusted internal functions are explicitly named. |
| Notifications | Company-status permission is `company.settings.update`; billing uses billing permissions. Email delivery rechecks eligibility; existing in-app rows are not rechecked. |
| Deployment | Migration 0007 embeds the readiness gate. Release order is migrate, read-only billing verification, then start. Protected-role provisioning is a separate reviewed operation. |
| Git | Preserve mixed redesign/authorization history in `ede36dc`. No reset, rebase, amend, force push or commit before user acceptance. |
| UI | Preserve the approved design decisions in `docs/design-system/planning/DECISIONS.md`; Phase 5 extends existing React and matrix work. |
| Phase 5 metadata | Permission resource/action/scope presentation is returned by the catalog serializer, derived in one backend module. It adds no permission capability or database column. Authorization still uses codenames. |
| Phase 5 Overview | The assigned-task widget uses the existing Project Management `mine=true` API and requires `tasks.view_own` plus module availability. It does not expose company tasks to a reader of project scope only. |
| Phase 5 role edits | Save preserves unavailable module grants in the submitted ID set and retains existing inactive grants server-side. Only active permissions from the catalog may be newly assigned. Protected-role rules stay intact. |
| Phase 6 delegation | A grant path needs an active actor account and membership even if the candidate role currently has no active grants. Inactive catalog grants do not confer effective access and are excluded from the delegation comparison; all active grants still require actor authority. |
| Phase 6 frontend refresh | During a permission refresh, or when the active user/company differs from the loaded context, the old grant set is hidden until a matching response succeeds. Direct APIs remain the security boundary if notification delivery is delayed. |
| Phase 6 QA seed | The guarded Phase 3C synthetic seed may close an older open Ace attendance sample before creating today's sample; this is QA-only data and needs disposable-database verification. |

Approvals still needed: persistent database access for the protected-role comparison; any persistent migration/grant change or deployment; breaking authorization contracts or new sensitive capabilities. Manual acceptance itself is a user decision, not inferred from source review or historical automated results.
