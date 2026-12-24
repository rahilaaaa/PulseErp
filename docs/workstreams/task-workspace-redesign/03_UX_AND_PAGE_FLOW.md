# Workspace UX and page flow

[R] Use the existing Pulse shell. The reference required sign-in. Exact demo composition, text, spacing, animations, breakpoints and popup behavior remain unverified. Layouts below derive from the brief and current Pulse controls. Do not add a role selector.

## Navigation

```mermaid
flowchart TD
  Entry[My Tasks · Board · Project Overview · Reports · Calendar · Notifications] --> W
  Project[Projects or My Projects] --> PD[Project details] --> W
  W[Task header] --> O[Overview]
  W --> S[Submissions]
  W --> R[Reviews]
  W --> C[Comments]
  W --> A[Activity]
  W --> Edit[Edit Task]
  W --> More[More] --> Policy[Assign policy]
  More --> Cancel[Confirm cancellation]
  More --> Reopen[Reopen]
  W --> Start[Start task]
  W --> Draft[Submit / Continue / Resubmit]
  S --> Draft
  O --> S
  O --> C
  O --> R
  S --> Detail[Submission page]
  O --> Detail
  R --> RD[Review drawer] --> Detail
  A --> AD[Activity drawer] --> Detail
  W --> Review[Review Work dialog]
  Detail --> Review
  Queue[Task Reviews queue] --> QueueDetail[Existing detail] --> Review
  QueueDetail --> W
  C --> New[New Comment]
  Draft --> Media[File preview]
  Detail --> Media
  C --> Media
```

Open /projects/tasks/:taskId with Overview as default. Use ?tab=submissions|reviews|comments|activity and URL filters. Make tab links real links with aria-current. Push a history entry on tab, page, drawer and detail navigation. Replace during search refinement. Reset paging when filters change. Unknown tabs normalize to Overview. A known forbidden target shows access feedback and a permitted return link without a data request for that section. Direct detail opens /projects/tasks/:taskId/submissions/:submissionId. Restore origin filters, row focus and position on Back. With no known origin, link to an authorized task surface. Keep the existing queue for reviewers who cannot open the workspace.

## Laptop wireframe

```text
[Permitted origin] / Project / Task code
Task title                         [Primary action] [Edit task] [More]
Status • Priority • Due date
Overview     Submissions     Reviews     Comments     Activity
─────────────────────────────────────────────────────────────────────
Description                           │ Task information
  Expand long text                    │ Assignee, assigned by, reviewer
Requirements                          │ Start, due, created, updated
  Policy · required · alternatives    │
Latest submission       View details  │ Latest decision    View review
Recent comments (up to 3)   View all  │ Feedback excerpt
```

Use the available workspace width, about 65/35 with a 1rem gap and top-aligned sections. Keep the action row and tab strip accessible inside the shell scroll owner. Limit sticky content at short heights. Let long titles wrap, clamp overview excerpts with a labeled expansion, and preserve whitespace in details. Display “No description”, “No due date”, “Not assigned” or “Not required” as appropriate. Show an authorized empty state only after a successful read. Remove absent restricted sections and reclaim their space.

Prioritize an eligible Review Work, then Start, Continue Draft, Resubmit or Submit Work. Show other permitted work in More, including policy selection, cancellation, reopen and New Comment for create-only access. Keep a single entry for each action on the current screen. Prefer the Comments toolbar for New Comment when that tab is active.

## Histories and dedicated details

| Surface | First row | Body | Navigation |
|---|---|---|---|
| Submissions | Search, status, submitter, dates, sort | Version, submitter, submitted time or Draft, status, permitted file/link totals | Page controls, View details, Continue if eligible |
| Submission page | Back, task code, version, state | Full work, submitter/time, image gallery, videos, documents, external links, reviewer and matching decision | Review Work when eligible, older decisions via Reviews |
| Reviews | Search, reviewer, decision, version, dates, sort | Version, reviewer, decision, feedback excerpt, time | Page controls, right drawer with full feedback, time, authorized evidence and version link |
| Comments | Count, New Comment, search, author, date range, file presence, sort | Initials or available avatar, name, timestamp, body, protected files | Load older or newer, preserve anchor. No empty action menus |
| Activity | Search, actor, event type, dates, version, order | Timeline of actor, verb, target, exact time and available version | Cursor controls, right drawer with field / previous / new, reason and links only where recorded and authorized |

Use text labels for statuses. Examples include “Added evidence”, “Requested changes on version 3” and “Changed reviewer”. Do not infer a screenshot from an upload of unknown type. Never render raw event codes or unrestricted JSON.

## Dialog behavior

- **Edit Task** groups task information, schedule and people. Hide unauthorized fields and empty groups. Search eligible candidates, preserve the current selection until changed and revalidate dates. Keep state transitions separate. One Save Changes, one Cancel. Confirm discard on dirty exit. Keep errors in the open form.
- **Submit Work** opens the existing draft or creates one on deliberate entry. Show version and policy checklist above the editor. Count trimmed description characters, list optional types, distinct-type alternatives and per-type/count/aggregate limits. Show the permitted file inputs, progress, retry, remove and HTTPS links. Show indeterminate checklist items when evidence is hidden. Save Draft accepts incomplete work. Await writes before final submit. Warn that successful file and link operations persist even after closing. Never imply that Cancel deletes a saved draft.
- **Review Work** identifies submission and version, supports Approve and Request Changes, shows feedback validation, and disables repeated sends. On stale state reload the decision and preserve unsent feedback for reference. **New Comment** supports text or files, removal before send, local previews, validation, retained input after failure and confirmation on success.
- **More** offers lifecycle and policy actions eligible on the current object. Cancellation names the task and focuses Keep task. A policy override displays active permitted choices, inherited default and the applicable reviewer requirement.
- **Media** opens a lightbox for images, controlled player for video and PDF or plain text viewer where supported. Preserve protected download for unsupported previews. Close the topmost layer first. Restore focus to the opener.
- **Mobile** stacks title, actions, scrollable tabs, description, key facts, requirements, and recent work. Collapse filters under a labeled button, keep applied filters visible, and switch wide rows to labeled lists or a named scroll region. Drawers and work dialogs fill the viewport with scrollable body and fixed reachable footer. At tablet widths stack when the workspace container falls below 760px. Avoid sticky header overlap at zoom.

## State transitions

```mermaid
stateDiagram-v2
  [*] --> ToDo
  ToDo --> InProgress: Assignee starts
  ToDo --> Cancelled: Cancel
  InProgress --> Cancelled: Cancel
  Cancelled --> ToDo: Reopen
  InProgress --> InProgress: Save draft
  InProgress --> InReview: Submit with review
  InProgress --> Completed: Submit without review
  InReview --> InProgress: Changes requested
  InReview --> Completed: Approved
```

```mermaid
stateDiagram-v2
  [*] --> Draft: Open or resume
  Draft --> Draft: Save or correct validation
  Draft --> Submitted: Successful submit
  Submitted --> Awaiting: Review required
  Submitted --> Final: No review
  Awaiting --> Final: Approve
  Awaiting --> Changes: Request changes
  Changes --> NewDraft: New version
  NewDraft --> Submitted: Resubmit
```

The second diagram describes user-visible steps. Stored submission status remains draft or submitted. A review is a separate decision. Changes leave the original submitted version immutable.
