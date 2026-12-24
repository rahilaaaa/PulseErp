# API and data requirements

[C] Add contracts inside the independent plugin. Keep legacy routes, HTTP methods, payloads, response shapes and existing Task Reviews callers compatible. See [audit](01_CURRENT_STATE_AUDIT.md) for the current call chain and [matrix](02_PERMISSION_AND_ACCESS_MATRIX.md) for the exact predicates.

## Proposed routes

Base W = `/api/plugins/project-management/tasks/{task_uuid}/workspace/`. Resolve active membership and module entitlement, then visible task. Treat every URL and filter input as untrusted. Scope related data by the resolved task and company. Check the specific read predicate again for detail, exportable counts, filter choices and evidence.

| Method and suffix under W | Contract |
|---|---|
| GET root | TaskReadSerializer-compatible task fields, revision, allowed action and editable-field sets, effective snapshot and configured upload limits. Return only permitted latest submitted row, latest decided review excerpt, editable draft hint and up to 3 recent comment previews. Include a pending review target only with individual read and effective decision eligibility. No full history or binary payload |
| GET people/ | Field = assignee or reviewer, search and cursor. Require existing member read scope plus field eligibility. Return up to 20 eligible membership IDs and display names, with a next cursor. Restrict reviewer eligibility against the proposed subject if the caller may change it. Recheck at save |
| PATCH root | Required revision plus changed title, description, priority, start_date, due_date, assignee_membership_id or reviewer_membership_id. Return updated permitted task state and revision. If visibility ends after a legitimate reassignment return 204 and leave workspace |
| GET submissions/ | Paged visible version summaries with ID, version, submitter display, state, dates, link count and authorized evidence summary. Distinguish submission status from review decision |
| GET submissions/{id}/ | Require exact task association and individual submission visibility. Include full description, snapshot, people, permitted files and links, actual review and permitted actions. Keep existing independent submission GET for queue access |
| GET reviews/ | Paged decided versions from the same list scope. Decision, version, reviewer display, decision time, bounded feedback excerpt and submission ID. Use matched detail for full feedback |
| GET comments/ | Cursor window, permitted filtered count, author display, created time, body and authorized file descriptors. No file contents |
| GET activity/ | Cursor window of typed events. Source, stable ID, time, permitted actor, readable type and authorized related reference |
| GET activity/{source}/{id}/ | Repeat scope and event visibility. Return only known previous/current values, permitted reason and links. Reject unknown sources and mismatched targets |

Use the existing plugin paging convention for page-number reads. Default to 25 rows. Return results and filtered count with navigation. For cursors use results, next and previous tokens with a count only where displayed. Use allowlisted order and filter keys, bounded search text and ISO dates interpreted in the application timezone. Reject invalid date ranges, invalid cursors and unsupported filters with field errors. Hidden filters must not alter counts in ways that disclose restricted data.

## Atomic editing

[V] C263 explicitly rejects dedicated workflow and assignment fields in ordinary PATCH. T172, T188 and R155 have separate rules. [R] Introduce a workspace command serializer and service. Share lower-level validation and persistence helpers with existing operations. Never chain three browser writes or call controllers from another controller.

1. Parse the changed fields. Reject extra fields, invalid IDs and attempts to write status, project, policy, actor or completion data. Validate field types with the existing serializers.
2. In transaction.atomic use services/locking.py:lock_task_chain. Lock project, task, then the affected pending submission if changing reviewer. Re-read task visibility, effective permissions, manager scope and lifecycle. Compare the prior revision with the locked state. Use the exact server updated_at plus assignment/reviewer snapshots and pending version identity for the revision. Check draft existence again under lock.
3. Validate each changed field separately. Use the resulting date pair and eligible assignment. Reuse reviewer checks with the resulting subject when reviewer changes. Preserve existing single-action rules. Do not add a new restriction on unchanged fields. Skip no-op changes.
4. Apply ordinary fields, assignment history and reviewer updates inside the same transaction. Propagate an eligible reviewer change to the pending submission only. Preserve existing audit event types, participants, deduplication keys and on-commit notification timing. Roll back all writes and callbacks on error.
5. Use 400 for validation, existing 403/404 semantics for denial or hidden objects, and 409 for stale workspace edits. Show reload and compare on conflict. Preserve edits in memory while still authorized. Never retry a mutation automatically.

## Preserve existing writes

- Use the task draft POST on user intent. It returns 200 for an existing draft or 201 for a new version. A writer without list rights may resume through this authorized response. Do not fetch history to discover a draft. List-only users receive no editing authority.
- Read requirements from the draft snapshot, falling back through the existing service. Count distinct evidence types per group. Trim description before checking length. Keep incomplete draft saving available. The backend makes the final decision, including hidden evidence. Policy overrides remain a separate write.
- Keep F/api.ts:193 upload progress and private access. Merge the returned draft without replacing unsaved description text. For links append the returned record. For successful DELETE remove only that ID locally. Retain failed inputs and already saved files. Serialize uploads within the dialog and await pending writes before submitting. If description save fails, stop the submit.
- [V] P/evidence.py:13–15 and :187 validate JPEG, PNG, WebP, PDF, DOCX, XLSX, CSV, TXT, MP4 and WebM by applicable type. Use policy limits and configured aggregate ceiling. Comment validation allows up to five files and 2,000 characters with text or a file. Keep private streaming, content type checks, no-store and nosniff responses. No public storage URLs.
- Submit using S312. Submit once, then read current state after ambiguous timeouts. R61 checks version, latest version, assignment and existing review under lock. Retain its decisions and error semantics. A failed refresh after success must report stale display separately from a failed write.
- Keep create-only comment results local to the acknowledgement. No unrequested comment or activity reads. On uncertain POST outcome avoid resending automatically. Where read access exists, offer reconciliation by refreshing the relevant list.

## Activity fidelity

[V] P/models.py:182,362 hold assignment records and audit before_state/after_state. K:task_activity currently exposes after_state, assignment destination and comment ID. S114,175,209,231,250,349 record drafts, evidence, links and submission. R103,194 record decisions and reviewer changes. T172 saves standard fields without recording a generic before/after event.

[R] Derive assignment changes from stored memberships, reviewer changes from stored IDs, and submission transitions from recorded statuses and versions. Resolve related labels only with access. A policy assignment is not proof of task creation. Do not fabricate due-date edits, priority changes, deleted filenames, avatars, reasons or historical names. Suppress inaccessible related events or fields before filtering. Never send raw policy snapshots or arbitrary JSON in timeline details. Future audit enrichment belongs to D.
