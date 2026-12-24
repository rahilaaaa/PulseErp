# Permission and access matrix

[V] All codenames in backticks below take the prefix `project_management.` from P/plugin.py:4–54. P and F are defined in [the audit](01_CURRENT_STATE_AUDIT.md). C numbers refer to P/controllers.py. T, S, R, K and Pcy refer to services/tasks.py, submissions.py, reviews.py, collaboration.py and policies.py respectively. Proposed UI and changes are [R].

## Enforcement boundary

- backend/apps/authorization/access.py:6–54 resolves active company grants through membership, company roles and active permissions, including owner handling. P/permissions.py:14 checks active company, installed module and method-specific grants. Use request.company and request.company_membership throughout. Resolve company-scoped objects before data projection.
- frontend/src/features/authorization/PermissionContext.tsx scopes permission state by user and company. components/PermissionGate.tsx hides during loading and rejects empty requirements. app/routes/ProtectedPermissionRoute.tsx handles loading, retry and denial. app/App.tsx:255–256 requires any task read permission. Mirror these gates plus server-provided object actions. Never infer rights from role names.
- **Visible** = task read rule below. **Manage** = `projects.manage_all` or `projects.manage_assigned` with the caller as project manager. **Open** project = active or on hold. **Project scope for S** = project manager, unremoved project member, or `projects.manage_all`. This differs from Manage.
- **Editable draft** = draft status and either submitter snapshot, subject snapshot, or `submissions.submit_on_behalf` with S project scope. Endpoint grants still apply. **Readable submission** = company-scoped and one of all, own subject, project scope, or assigned reviewer as described below.

| Feature | Existing permission | Additional scope | UI behavior | Backend enforcement | Proposed change |
|---|---|---|---|---|---|
| View task | `tasks.view_own`, `tasks.view_project`, `tasks.view_all` (any) | Assignee snapshot, manager/unremoved project member, or company-wide respectively | Show workspace after resolution | C263, T81, repositories:361 | Repeat for each workspace URL |
| Edit title/description | `tasks.update` | Visible, Manage, Open | Editable only when allowed | C263, T172 | Changed fields only |
| Priority | `tasks.update` | Same | Allowed choices | C263, serializers:107 | Validate in combined command |
| Start/due dates | `tasks.update` | Same, end not before start | Inline field errors | T101,172 | Compare resulting pair |
| Assignee | `tasks.reassign` | Visible, Manage, Open, no draft or version, active company user on project | Show eligible picker | C299 also accepts `tasks.assign`, T188 requires reassign, T94 | Follow service |
| Reviewer | `tasks.assign` or `tasks.reassign` | Visible, Manage, Open, To Do/in progress/in review, review required. Active reviewer with review permission, manager or project member, different from subject | Separate picker | C718, R155, Pcy292 | Preserve pending version propagation |
| Look up people | `members.view` plus `projects.view_all` or qualifying `projects.view_own` | Own requires project manager or current project member. Project read is distinct from task read | Only fetch candidates for an editable field with authorized directory access | C130, services/projects.py:21,56,198, T94, R174 | Narrow results within existing reads. No automatic directory grant |
| Change status / Start | `tasks.update_own_status` | Visible, assignee, To Do, active project | Start task | C289, T220 | No free status field |
| Cancel | `tasks.cancel` | Visible, Manage, Open, excludes completed, cancelled and in review | Confirm | C315, T235 | More menu |
| Reopen | `tasks.reopen` | Visible, Manage, active project, cancelled | Reopen | C325, T254 | More menu |
| Read policy choices / override | `policies.view` for list, `policies.assign` for write | Manage for assignment, no draft/version, active policy and reviewer rules | Show snapshot. Offer existing To Do control with permitted choices | C386,498, Pcy331 | Separate policy action. Service has no To Do check |
| Open or resume | `submissions.create` for subject, `submissions.submit_on_behalf` for others | In progress, S project scope for others, editable if existing | Submit or Continue | C518, S68,99 | Use existing create-or-get response |
| Save / edit | `submissions.create` or `submissions.submit_on_behalf` | Editable draft | Save Draft | C544, S49,122 | Preserve partial description |
| Final submit / resubmit | `submissions.create` if subject, else `submissions.submit_on_behalf` | Editable, Open, in progress, valid policy and reviewer | Submit or new version after changes | C573, S312, Pcy375 | Revalidate under lock |
| List versions | `submissions.view_own`, `submissions.view_project`, `submissions.view_all` (any) | List gate then S39 per row. Own means subject, project requires S scope, all is company-wide. Assigned-reviewer branch also participates once list gate passes | Authorized history only | C518, S255 | Translate exact predicate into queryset |
| Read version / embedded review | List grants or `submissions.review` | S39, reviewer branch requires reviewer snapshot match | Allow qualifying individual detail | C544, S277 | Check task/version pairing |
| View evidence metadata | `attachments.view` | Authorized parent response | Hide counts, types and names if absent | submission_serializers.py:125–134 | Apply to aggregates too |
| Upload | `attachments.upload` | Editable draft, allowed content, count/size limits | File picker per allowed type | C586, S139 | Independent progress |
| Remove | `attachments.remove_draft` | Editable draft | Only on visible files | C604, S196 | Update local draft after 204 |
| Preview / download | `attachments.download` and `attachments.view` | Readable parent | Authenticated viewer | C617, S380 | Recheck on each stream |
| Add / remove link | `submissions.create` | Editable, added URL must be allowed HTTPS without credentials | Independent link actions | C640,656, S217,238 | Use returned link or remove by ID |
| Pending review queue | `submissions.review`, `submissions.view_project` or `submissions.view_all` | Pending queue scope, repositories:420–438 | Preserve queue outside workspace | C669, R131 | Keep alternate access |
| Review work | `submissions.review` | Assigned active reviewer with project eligibility, neither submitter nor subject, Open, latest submitted version, in review, undecided | Review Work | C697, R61–81 | Server computes eligibility |
| Approve | `submissions.review` | Same, optional feedback | Completes task | R82–128 | Confirm version |
| Request changes | `submissions.review` | Same, trimmed feedback required, max 5,000 | Returns to in progress | R82–128 | Inline validation |
| Review history | Same as list for rows, detail for single decision | One review per version | Reviews tab and drawer | models.py:316, submission_serializers.py:110 | Derive from readable versions |
| Discussion / files | `comments.view` | Visible task and company | Count, history, file controls | C733,758, K:list_comments/get_comment_attachment | Separate file loader |
| Create comment | `comments.create` | Visible task, body or files | New Comment even without discussion read | C733, K:add_comment | No list fetch for create-only |
| Edit comment | `comments.update_own` catalog | [NF] write endpoint | Hidden | plugin.py:44 | D only |
| Delete comment | `comments.delete_own` catalog | [NF] write endpoint | Hidden | plugin.py:45 | D only |
| Moderate / reply | `comments.moderate` catalog, [NF] reply grant | [NF] operation | Hidden | plugin.py:46, urls.py | D only |
| View activity | `activity.view` | Visible task | Timeline and filters | C780, K:task_activity | Scope related information before aggregation |
| Activity detail | `activity.view` plus applicable related reads | Same task and source record | Allowlisted differences | [NF] detail endpoint | Repeat checks on drawer load |

[R] A missing read is never inferred from a write. Keep dedicated write responses within their existing contracts. In particular, the queue, submission detail and workspace have distinct entry requirements. Never use a broad list endpoint as a fallback after a denial.
