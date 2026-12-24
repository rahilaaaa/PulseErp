# Task Workspace · Current state audit

24 December 2026 · ui-organise working tree · Source inspection only

The screenshots document the original long page. The working tree already contains an intermediate redesign. Treat the current files, including untracked evidence components, as the integration baseline. No runtime or persistent data was inspected.

**[V]** verified in source · **[I]** inferred from code or screenshots · **[NF]** not found in the inspected implementation · **[R]** recommended. These labels apply throughout this set. Proposed behavior in documents 03–09 is [R] unless marked otherwise.

## Reading order

[Access matrix](02_PERMISSION_AND_ACCESS_MATRIX.md) · [UX](03_UX_AND_PAGE_FLOW.md) · [Components](04_COMPONENT_ARCHITECTURE.md) · [Contracts](05_API_AND_DATA_REQUIREMENTS.md) · [Scale](06_PERFORMANCE_AND_SCALABILITY.md) · [Phases](07_IMPLEMENTATION_PLAN.md) · [Acceptance](08_TESTING_AND_ACCEPTANCE.md) · [Decisions](09_DECISIONS_AND_RISKS.md)

## What exists

[V] Paths below use F = `frontend/src/features/project-management/` and P = `plugins/project-management/src/pulse_plugin_project_management/`. Line numbers refer to the inspected working tree. F/pages/TaskDetailsPage.tsx is the main entry, F/pages/TaskReviewsPage.tsx:42–59 handles queue review. F/api.ts calls the shared Axios client. P/plugin.py:57 and P/urls.py:61–80 bind the independent Django plugin. P/controllers.py dispatches DRF requests through services. Repository numbers refer to P/repositories.py. P/services/collaboration.py also accesses the comment attachment model directly. New data reads belong in repositories.

| UI → client in F/api.ts | Existing route under /api/plugins/project-management/ → controller line | P/services/ → repository or model | Redesign destination |
|---|---|---|---|
| Load task 123 | GET tasks/{id}/ → 263 | tasks.get_task:167 → visible_tasks:361, task_in_queryset:399 | Header and Overview |
| Save fields 135 | PATCH same → 263 | tasks.update_task:172 → lock_project:222, lock_task:323, save_task:346 | Edit Task, one transaction |
| Members 57, reassign 139 | GET projects/{id}/members/ → 130, POST tasks/{id}/reassign/ → 299 | active_project_members:210, tasks.reassign_task:188 → active_member_for_company:297, assignment_history:331 | Eligible Assignee picker |
| Reviewer 239 | POST tasks/{id}/reviewer/ → 718 | reviews.reassign_reviewer:155 → pending_submission_for_task:441, lock_submission:76, save_submission:111, create_audit_event:63 | Eligible Reviewer picker |
| Start 127, cancel 131, reopen 143 | POST tasks/{id}/{start,cancel,reopen}/ → 289,315,325 | tasks:220,235,254 → locks and save_task:346 | Header lifecycle commands |
| Policy choices 163, override 181 | GET submission-policies list → 386, POST tasks/{id}/submission-policy/ → 498 | policies.policy_visible:390, assign_task_policy:331 → policies_for_company:33, task_has_submissions:72, save_task, audit | Overview requirements and More |
| History 184, detail 230 | GET tasks/{id}/submissions/ → 518, GET submissions/{id}/ → 544 | submissions:255,277 → submissions_for_task:94, submission_for_company:82 | Paged versions and full detail |
| Open draft 187, save 190 | POST task submissions → 518, PATCH submission → 544 | submissions:99,122 → active_draft_for_task:98, latest_submission_version:103, create/save_submission:107–111 | Submit Work dialog |
| Upload 193, remove 200 | POST submissions/{id}/attachments/ → 586, DELETE attachments/{id}/ → 604 | submissions:139,196 → attachment_count/total_bytes:126–130, save/delete_attachment:144–149, storage and audit | Draft evidence |
| Preview/download 203–210 | GET attachments/{id}/download/ → 617 | submissions.download_attachment:380 → submission_attachment:116, private stream | Protected viewer |
| Add/remove link 220–223 | POST submissions/{id}/links/ → 640, DELETE submission-links/{id}/ → 656 | submissions:217,238 → create/delete_submission_link:167–171 | Draft links |
| Submit 226 | POST submissions/{id}/submit/ → 573 | submissions:312 → locking.lock_task_chain, evidence_types_for_submission:136, link_count:163, save_submission/task and audit | Dialog footer |
| Queue 233, decide 236 | GET task-reviews/ → 669, POST submissions/{id}/review/ → 697 | reviews:131,61 → review_queue_base/visible_to:420–438, review_for_submission/create_review:451–455 | Retain queue, share decision dialog |
| Discussion 242–245 | GET/POST tasks/{id}/comments/ → 733 | collaboration.list_comments/add_comment → comments_for_task/create_comment:463–467, TaskCommentAttachment | Comments and New Comment |
| Comment file 251–254 | GET comment-attachments/{id}/download/ → 758 | collaboration.get_comment_attachment → company-filtered attachment, visible task, private stream | Protected viewer with comment loader |
| Timeline 264 | GET tasks/{id}/activity/ → 780 | collaboration.task_activity → submission_ids_for_task:447, comments_for_task:463, assignments_for_task:471, audit_events_for_task:475 | Activity and event drawer |

## Gaps in the intermediate version

- [V] TaskDetailsPage:49–85 loads policies and members during task setup and conditionally downloads entire histories. Failed comment/activity reads become empty arrays. Tab switches suppress some stale updates but do not abort requests. Unknown or disallowed tab values can leave a blank body.
- [V] Lines 95–122 and 255–263 expose three saves in one edit dialog. Project management checks use broad permission flags. Project relationship, active status and reviewer eligibility need authoritative resolution.
- [V] Lines 145–210 open drafts on demand and save text before submission. Continue Draft depends on local state. File removal and link changes reload the entire submission list, which can fail for a writer without list access. Some grant combinations permit posting a comment without reading discussion.
- [V] Lines 225–338 contain URL tabs, dialogs, a confirmation, a full version list and latest review. Overview lacks recent previews. Reviews cannot browse past decisions. History filtering, bounded responses and a dedicated detail route are missing.
- [I] The submitted screenshots show repeated draft information and lengthy gaps beside forms at laptop size. Retaining unbounded lists in separate tabs would still make older items difficult to find.
- [NF] No applicable AGENTS.md or CLAUDE.md, TanStack Query setup, threaded comment operations, or review file writes were located. Catalog grants for own-comment changes exist. See document 02.

## Conventions checked

[V] See [architecture](../../layered-architecture/02-target-architecture.md), [frontend guide](../../design-system/FRONTEND_GUIDE.md), [authorization handoff](../authorization/SESSION_HANDOFF.md), frontend/src/app/App.tsx:255, app/navigation/access.ts:31–44 and shared/components/ModalFrame.tsx:17. Earlier acceptance records refer to different code. This audit records no new test passes.
