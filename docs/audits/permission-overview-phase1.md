# Phase 1: common workspace Overview

`/dashboard` is available after authentication, active company selection, a successful company-context check, and completed onboarding. The context API enforces active membership and company status; the existing onboarding-status API verifies workspace setup. The Overview shell itself requires no business permission. Both checks fail closed if access cannot be verified.

Cards use effective permissions. Company user counts and invitations require `users.view`; the installed module card requires `modules.view`. HRMS content is requested only when the module is installed, enabled, entitled, and available, and the member holds at least one relevant HRMS permission. The HRMS dashboard API still applies company and module guards and returns only authorized sections. Attendance actions can appear with their respective action permissions without exposing attendance history. Personal sections require an active employee linked to the current membership.

The permission context accepts only the newest in-flight response. During a permission refresh, the Overview gate hides existing cards; a failed context refresh leaves the workspace closed. Dashboard instances are keyed to company and effective permissions, and the sidebar module list is tagged to its company.

`dashboard.view` remains defined and existing grants remain unchanged. It no longer controls the main Overview route or its navigation link. Its remaining catalog and system-role entries are retained for compatibility in this phase. A later phase can deprecate the codename after auditing external clients, stored role grants, and any deployed consumers; removing it here would create unnecessary permission-data churn.

The HRMS and Project Management overview routes keep their existing access behavior. Their feature routes remain independent of those overview routes.

## Phase 1 acceptance record

### Manual browser verification — user-confirmed

On 21 December 2026, the user reported successful completion of all 12 requested browser acceptance scenarios. This is the user's manual verification; Codex did not independently observe the browser session:

1. Employee with HRMS permissions and no `dashboard.view`.
2. Active member with no business permissions.
3. Employee with check-in permission only.
4. Employee with check-out permission only.
5. Employee without a linked active employee record.
6. Company without an available HRMS module.
7. Suspended or unauthorized company membership.
8. Switching companies with different permissions and module availability, including the requested network and stale-state inspection.
9. Live permission revocation with the Overview open, including the requested network and stale-response inspection.
10. Existing company administrator functionality.
11. Existing HRMS and Project Management overview and feature routes.
12. Direct API requests without required permissions.

### Automated verification — performed by Codex

The unified core, HRMS, and Project Management regression command ran 621 tests: 619 passed, 2 skipped, 0 failures, and 0 errors. The skipped tests require a real ClamAV daemon; they were not counted as passes. Django system checks passed, `makemigrations --check --dry-run` found no model changes, and `migrate --plan` showed no pending operations. The frontend production build passed. Lint exited successfully with 41 warnings, and `git diff --check` passed. Direct API checks against a separate disposable QA database covered permission-limited members, attendance actions, missing employee mappings, unavailable HRMS, suspended membership, company switching, revocation, administrator access, and denied requests. Codex removed the QA database and temporary files afterward.
