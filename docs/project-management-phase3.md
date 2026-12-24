# Project Management Phase 3

Phase 3 adds configurable task submission policies, versioned drafts and private evidence to the Project Management plugin. It follows the plugin's controller, service and repository layers and keeps Project Management independent of HRMS.

## Policy behavior

The effective task policy is resolved in this order: task override, project default, active company default, then the safe system default. The system default requires a non-empty written description of at least 20 characters and reviewer approval. Tasks keep an immutable JSON snapshot of the policy that was effective when assigned. A later policy edit or default change does not rewrite that snapshot. Explicit reassignment is audited and disallowed after a submission exists.

Policy configuration supports allowed and required evidence types plus one-or-more typed alternatives (for example, one image or document). Configuration validation prevents required evidence outside the allowlist and invalid alternatives. Only active company policies may be used for new assignments. The database enforces one active company default at a time. Policies are deactivated rather than deleted.

Review-required submissions transition tasks to `in_review`; the review and request-changes actions are Phase 4 work. Review-free submissions transition tasks to `completed` only after backend evidence validation. Generic task updates cannot set workflow state to completed.

## Existing tasks and migration

Migration `0005_task_reviewer_task_reviewer_membership_id_snapshot_and_more` adds the policy, submission, evidence, audit and reviewer records and backfills existing tasks with the safe system-default snapshot. It preserves task status and assignment. The task policy foreign key remains nullable for compatibility; every newly created submission copies the task's effective snapshot. At migration time the isolated restore clone contained zero Project Management tasks, so the backfill matched zero rows; fictional QA tasks were added there afterward. Apply this migration to a production/persistent database only after separate approval.

## Private evidence

Development uses `PrivateEvidenceStorage`, rooted outside normal public media and configured with `PROJECT_MANAGEMENT_PRIVATE_STORAGE_ROOT` or `PULSE_PM_PRIVATE_STORAGE_ROOT`. Files get a random key and sanitized display filename; public URL generation raises an error. Downloads stream through an authenticated, permission and tenant-scoped endpoint with attachment, `nosniff`, private cache and CSP headers. The backend also enforces a configurable 150 MiB aggregate attachment limit per submission (`PULSE_PM_MAX_SUBMISSION_BYTES`) while holding the submission row lock.

Default limits are 25 MiB per image, 25 MiB per document, 100 MiB per video and 10 attachments per submission. Policy limits may reduce those maximums. Accepted formats are JPEG, PNG, WebP, PDF, DOCX, XLSX, CSV, TXT, MP4 and WebM; extension, bounded content inspection and container checks are used instead of client MIME data. Macro-enabled office files, encrypted/unsupported archives, executables and unsupported formats are rejected. Files are not malware-scanned; production deployment must add malware scanning or an equivalent quarantine gate before broad use. No binary media is stored in PostgreSQL, and video transcoding/streaming is out of scope.

`cleanup_pm_evidence` removes unreferenced private files older than seven days. Schedule it only where the configured storage supports safe listing; remote object storage adapters need their own listing implementation before this command is used.

## API surface

Routes are mounted under `/api/plugins/project-management/`:

- `GET/POST submission-policies/`, `GET/PATCH submission-policies/{id}/`, `POST submission-policies/{id}/deactivate/`, `POST submission-policies/default/`
- `POST projects/{id}/submission-policy/` and `POST tasks/{id}/submission-policy/`
- `GET/POST tasks/{id}/submissions/`, `GET/PATCH submissions/{id}/`, `POST submissions/{id}/submit/`
- `POST submissions/{id}/attachments/`, `DELETE attachments/{id}/`, `GET attachments/{id}/download/`
- `POST submissions/{id}/links/`, `DELETE submission-links/{id}/`

Endpoints use the canonical `project_management.*` permissions and resolve object scope separately. Permission synchronization registers 49 Project Management permissions (Phase 5 added `workload.view`). It does not assign them to company roles. Historical inactive permissions remain inactive and were checked for grants.

## Acceptance and limitations

The focused plugin test package is `pulse_plugin_project_management.tests`. The complete regression command is documented in `docs/testing.md`. A limited live pass in the isolated QA UI confirmed native module navigation, project creation/list/detail, employee membership, project activation, and creating a company-default submission policy with required evidence and review. That pass exposed and led to fixes for an async task form reset bug and a missing-reviewer validation gap. Post-fix task and submission flows have not been confirmed in the browser; employee drafts, uploads, submission, reviewer/auditor scope and responsive-page acceptance remain open. Reviewer approval, request-changes/resubmission, malware scanning and remote storage adapters remain out of scope for this phase.
