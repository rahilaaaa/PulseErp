# Performance and scalability

[B/C] Targets are 1,000 submissions, 1,000 decisions across distinct submitted versions, 10,000 comments and 50,000 activity records on a task. These are acceptance fixtures. No live timing or query measurements are claimed.

## Cost controls

| Read | Current [V] | Planned [R] |
|---|---|---|
| Overview | F/pages/TaskDetailsPage.tsx:49–85 fetches task, optional lists and tab data via effects | One scoped summary with bounded previews. Fetch member or policy options only on demand |
| Submissions | S255 loops through versions using per-row visibility. submission_serializers.py checks permissions during serialization | Filter in SQL before pagination. Compute permission set and project relationship once per request. Use select_related for identities, correlated counts or separate aggregates without attachment × link fan-out. Slice before serialization |
| Reviews | Existing pending queue uses ProjectPagination at controllers.py:669. Version list embeds decisions | Reuse pagination pattern for decided versions. Join one-to-one review, select reviewer and truncate excerpt in query. Fetch full text on demand |
| Comments | K:list_comments prefetches every attachment on the task | Order by created_at and pk, select author, prefetch attachments for a bounded slice only. Filter file presence with Exists. Count scoped matches at initial load and on filter change |
| Activity | K:task_activity materializes all version IDs and merges three complete lists in memory | Use a scoped submission subquery plus task target predicates. Push down all visibility, date, actor and type filters. Merge bounded ordered candidates from each source |
| Files | F/components/EvidenceActions.tsx loads protected blobs when opened | Preserve lazy download, limit concurrent previews and release each object URL. Use upload progress per file and do not prefetch video bytes |

## Stable ordering

1. Submissions default to version descending with ID tie-breaker. Reviews default to decision time descending with ID tie-breaker. Limit to 25 per page, max 50, allow the reverse sort. Keep filters on the server.
2. Comments and activity default newest first. Use a cursor over timestamp, fixed source rank and primary key. For comments the source is constant. Bind the opaque cursor to task, filters, order and caller context. Reauthorize every request. On invalidation restart the current filtered view.
3. For activity, give audit, assignment and comment records distinct source ranks. Apply the lexicographic boundary, fetch at most limit + 1 from each source, merge in the requested direction and emit at most limit results. Reverse traversal inverts comparison and restores display order. A full page advances using its last emitted tuple. Never offset into the merged Python list.
4. Resolve authorized actor and submission labels in batches. Search allowlisted display fields only. Version filters use records with a verified version link. When concurrent inserts arrive, offer refresh at the top. Anchor the first visible stable row before prepending or pruning. Retain at most three 25-row windows and recover discarded pages by cursor.

## Frontend request lifecycle

- Key in-memory results by user, company, membership, effective permission generation, task, section, normalized filters, order and cursor/page. No sensitive history in persistent browser storage. Abort outgoing reads and reject stale completions on context changes. Recheck on focus or permission refresh. A 403 or visibility loss clears affected data, drawers, selections and blobs before offering a safe return.
- Debounce search by 300 ms. Cancel superseded GETs, deduplicate same-key reads and avoid background requests to hidden tabs. Show loading separately from a valid zero count. Prevent duplicate saves and final submissions while pending.
- After edits refresh summary, affected list/task caches, eligible choices and activity. Submission writes invalidate draft, summary, relevant version pages and activity. Decisions also invalidate reviews and queue. Comment writes invalidate authorized comment previews, pages and activity. Mark inactive data stale and fetch only on demand.

## Database and measurement

[V] P/models.py:262–273 provides unique task/version, one draft per task and task/status indexes. Reviews are one-to-one at 316. Comments have task/created_at at 345. Audit has company/created_at at 376. P/repositories.py:475 matches task and submission targets. No generic historical field-change log was located.

[R] Use disposable PostgreSQL fixtures, query capture and EXPLAIN ANALYZE with buffers for first, deep and filtered reads. Compare 1 versus 25 returned rows and small versus target histories. Record SQL count, plan, rows examined, serialized bytes, cold/warm p50 and p95 latency, rendered row and network counts. Compare against the existing tests/test_query_budgets_tasks.py and tests/test_phase6_latency.py methodology. Fail for N+1 growth, unbounded payloads or missing authorization predicates. Include equal timestamps, sparse results and concurrent inserts.

Only propose additional indexes if measurements show a concrete bottleneck. Candidates are task/created_at/id for comments, task/assigned_at/id for assignments and company/target_type/target_id/created_at/id for audit. Check existing indexes, selectivity and write cost first. No migration is required for the proposed contracts. Any later index change needs its own measured justification, migration review and rollback.
