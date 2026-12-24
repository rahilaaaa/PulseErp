# HRMS Persistent Database Authorization Impact Assessment

Written for: the maintainers who decide whether the Phase 3 permission structure can be kept and what needs approval before any transition.

## 0. Summary

- **Method:** read-only assessment of the persistent Pulse database (`pulse`, localhost:5432). Every connection ran in a server-enforced read-only session. A write probe was rejected by the server before any analysis.
- **Result on the actual data:** the current grants give the same record access under the Phase 3 code as under the pre-change code. The legacy oracle, run from the pre-change commit on the same data, produced identical per-membership results.
- **Scoped permissions are not in the persistent database.** Nine active scoped codenames from the catalog have no rows there. No role holds any scoped permission, so the new scopes have no effect on the actual data today.
- **Conclusion:** the existing permission structure is safe to retain. Synchronizing the nine catalog rows, attaching any scoped grant, and deactivating any legacy permission each require separate approval (section 9).
- **Limits:** one company, five memberships and four employees make this a small sample. The command's loss and expansion checks are partly structural, so their zeros are not sufficient evidence on their own (section 6).

## 1. Scope and authorization

- Authorized by the owner for a strictly read-only assessment of the persistent database.
- Allowed: reads, in-memory evaluation, aggregate reporting.
- Not done: no migration, no permission synchronization, no role or membership change, no legacy deactivation, no write-capable command, no push. Employee personal data is not reported. Company names, emails and employee names are not in this document.

## 2. Database safety verification

### 2.1 Target identity

- Database name `pulse` on `localhost:5432`, read from the root `.env`. Credential values were not printed.
- The overlay refuses any name beginning with `pulse_qa_` or `test_`. The QA and test databases were not used.

### 2.2 Read-only enforcement

- A settings overlay outside the repository (`scratchpad/assess/readonly_assessment_settings.py`) adds `-c default_transaction_read_only=on` to the connection options of every connection. The server then runs each session as read-only.
- Pre-flight output: `default_transaction_read_only: on`, `transaction_read_only: on`, `current_database: pulse`.
- Write probe: `UPDATE django_migrations SET name = name WHERE false` returned `cannot execute UPDATE in a read-only transaction`. The probe was designed to change no rows even if it were not rejected.

### 2.3 Command and dependency review

- `hrms_scope_impact` reads only. The three evaluator modules it calls (`apps/authorization/access.py`, `apps/company_modules/services/availability.py`, `pulse_plugin_hrms/services/scope.py`) were searched for `save`, `create`, `get_or_create`, `update`, `delete`, `bulk_*` and cache writes. None were found.
- No application defines a startup hook (`ready()`), so `django.setup()` performs no database write.
- The command writes only JSON to standard output.

### 2.4 Limits of the enforcement

- Read-only is enforced per session by the server, not by a database role. A role with only `SELECT` privileges would be a stronger guarantee. Creating such a role changes the persistent database, so it is not done here and needs approval if wanted.
- A session can override its own setting. The overlay and the command do not.
- Absence of writes is supported by the enforcement and the code review. It is not proven by a before-and-after diff of the database, which would have required a separate snapshot.

## 3. Persistent data inventory (aggregate)

| Item | Value |
|---|---|
| Companies | 1, active |
| Memberships | 5, all active (1 owner, 4 member) |
| Membership role rows | 5 (no membership has more than one role) |
| Employees | 4, all active; all linked to a membership; 3 have a reporting manager |
| Active memberships with no employee record | 1 |
| HRMS module | installed and enabled in 1 company |
| HRMS permission rows | 39 total, 16 active |
| HRMS catalog definitions | 48 (25 active) |
| Catalog codenames missing from the database | 9 active, all scoped read codenames (`employee`, `attendance`, `leave` × `view_own`, `view_team`, `view_all`) |
| Database codenames missing from the catalog | 0 |
| HRMS role-grant rows | 38 across 16 distinct existing codenames |
| Scoped grants in any role | 0 |
| Pending migrations (plan computed read-only) | 0 |

## 4. Assessment results

### 4.1 Exact totals from `hrms_scope_impact` (actual database)

| Total | Value | Meaning |
|---|---|---|
| companies_scanned | 1 | |
| memberships_scanned | 5 | |
| legacy_holders | 5 | memberships holding a legacy `*.view` grant (owner bypass included) |
| new_scoped_holders | 0 | memberships holding any scoped grant |
| cross_role_widening | 0 | legacy view plus manage split across roles |
| manage_dependent_widening | 9 | (membership, resource) pairs where legacy view and broad manage coexist, so legacy access is company-wide |
| owner_bypass | 1 | owner memberships that receive every active permission |
| missing_mapping | 1 | active memberships with no employee record |
| inactive_mapping | 0 | active memberships whose employee record is inactive |
| direct_reports | 3 | direct-report links |
| module_unavailable | 0 | |
| unexpected_loss | 0 | old minus proposed (employees) |
| unauthorized_expansion | 0 | adapter minus old (employees and records) |
| proposed_record_loss | 0 | old minus proposed (records) |
| proposed_record_expansion | 0 | proposed minus old (records); intentional expansion |
| unresolved | 0 | adapter and old differ on any resource |

Repeated execution: the command was run twice with identical output in the earlier synthetic test. It was run once on the persistent database here.

### 4.2 Executed legacy oracle comparison (actual database)

The pre-change code from commit `d79a90b` was extracted to a scratch folder and loaded with the same read-only overlay. Its `authorized_employees` and the current one were run on every active membership, for both the employee and attendance scopes. Only counts and hashes were compared.

- Memberships compared: 5.
- Identical per-membership digests: 5 of 5. Mismatches: 0.
- Module source check: `get_company_permissions` and `availability.py` are unchanged between `d79a90b` and `HEAD`. `authorized_employees` is identical in logic. The only added code is a constant (`READ_RESOURCES`).
- Employee-scope counts per membership (oracle): 4, 4, 1, 4, 1. Attendance-scope counts: 4, 4, 1, 4, 1.
- Re-verified on 2026-12-22. Both snapshots were run again through a path-isolated wrapper (`run_snapshot.py`, outside the repository) that puts the snapshot's own `backend` and `plugins/hrms/src` first on the import path and removes the editable-install finder. Each run's module-path assertion passed. The first attempt in this session loaded the current plugin for the pre-change snapshot and failed its assertion; that attempt produced no pre-change result and is not counted. The digests above are from the successful run.

### 4.3 In-memory projection of new scopes (actual database)

Each new scope was added to each active membership in memory, one at a time. Nothing was saved. The table counts employees newly visible to that resource's evaluator.

| Added scope | Resource | Memberships gaining | Employees newly visible |
|---|---|---|---|
| view_own | employee | 2 | 2 |
| view_own | attendance | 0 | 0 |
| view_own | leave | 0 | 0 |
| view_team | employee, attendance, leave | 0 | 0 |
| view_all | employee | 2 | 8 |
| view_all | attendance | 2 | 6 |
| view_all | leave | 2 | 6 |

Reading the projection: team scope adds nothing on this data, because legacy already covers the managers' reports. Own scope reveals only a membership's own record. Company-wide scope reveals employees to two memberships that do not see them today.

## 5. Synthetic results (separate from the actual data)

These come from the test suite and use fixtures, not the persistent database.

- `test_command_is_read_only_repeatable_and_exact`: checks that the command changes no row, that repeated runs match, and that its output keys are limited to integers. It also checks exact totals on a fixture (2 companies, 12 memberships, expected proposed expansion 26).
- `test_detects_injected_loss_of_legacy_access` and `test_detects_injected_adapter_expansion`: patch `read_employees` as the command sees it. They show that the command reports loss and expansion when the proposed or adapter path is faulty.
- Other acceptance tests cover own, team and company-wide scope rules, reassignment, tenant isolation, suspended memberships, owner bypass, and minimal responses.

These tests ran in the unified backend regression: 655 tests, OK, 2 skipped (ClamAV), on the current code. Synthetic results are not evidence about the persistent database. They show the code behaves as specified on fixtures.

## 6. Interpretation of the zero totals

The zeros are not sufficient evidence on their own. The reasons:

1. **Loss and expansion checks are structural for the legacy path.** `unexpected_loss` compares the oracle with `read_employees`. For a legacy holder, `read_employees` calls the same `authorized_employees` function. A fault inside the oracle therefore shows up on both sides and is not reported. The fault-injection tests confirm the command detects faults in the proposed or adapter path only.
2. **The executed comparison closes part of this gap.** It runs the pre-change oracle from `d79a90b` on the same data, so a change to the oracle would show up there. It does not cover a change to `read_employees`, which the command does check.
3. **`unresolved` counts record mismatches only.** It does not detect the nine catalog codenames missing from the database. That gap was found by the inventory (section 3).
4. **Proposed expansion is zero because no scoped grant exists.** It says nothing about what a future grant would reveal. Section 4.3 is the relevant evidence.
5. **The sample is small.** One company, five memberships and four employees cannot show behavior at scale.

## 7. Risks

| ID | Risk | Evidence | Severity | Mitigation |
|---|---|---|---|---|
| R1 | Synchronizing the catalog writes nine new rows to the persistent permission table | Section 3 | Medium | Approval; backup first; no grants attached at sync |
| R2 | Narrowing legacy company-wide access would reduce visibility for nine (membership, resource) pairs | Section 4.1, `manage_dependent_widening` | High | Keep legacy grants active; any narrowing needs approval |
| R3 | Owner memberships receive every active permission, so they gain the nine new codes at sync | Section 4.1, `owner_bypass` = 1 | Low | Expected; owners already see company-wide data through legacy |
| R4 | Granting company-wide scope to a membership reveals other employees | Section 4.3: up to 8 employees for two memberships | High | Approval for any scoped grant; pilot first |
| R5 | A membership without an employee record gets no own or team benefit from new scopes | `missing_mapping` = 1 | Low | Document; HR linking is a separate action |
| R6 | The command's loss and expansion checks cannot detect a fault in the oracle | Section 6 | Medium | Use the executed oracle comparison (section 4.2) for future checks |
| R7 | Unresolved catalog codenames are not reported by the command | Section 3, nine missing codes | Medium | Add an inventory check before any sync |
| R8 | Results come from one small company | Section 3 | Medium | Repeat in a larger or representative environment before broad rollout |

## 8. Compatibility findings

- **Existing grants remain valid.** All 38 HRMS role-grant rows reference existing codenames (legacy, action, management and request codes) that remain active. No grant depends on a new codename, so no grant needs replacement to keep current access.
- **Existing record access is unchanged.** The pre-change oracle and the current oracle agree on every active membership.
- **Owner bypass is unchanged.** `get_company_permissions` is identical to the pre-change code.
- **Multi-role combinations do not occur.** No membership has more than one role, so cross-role widening is not present in the data today. It remains possible after grants are added.
- **Legacy grants must stay active.** Five of five memberships hold a legacy view grant, and they depend on it for current access. Deactivating any legacy permission would remove access and is not recommended in this phase.

## 9. Conclusion and approvals

**Is the existing permission structure safe to retain?** Yes. On the current data the record access under the Phase 3 code matches the pre-change code, and no existing grant needs to change.

**Does a permission transition need additional approval?** Yes, in three separate steps:

1. **Synchronize the nine catalog codenames** (a write to the persistent permission table). Requires approval. Attach no grants at sync.
2. **Attach any scoped grant to a role** (own, team or company-wide). Requires approval and the projection in section 4.3 for that role.
3. **Deactivate or narrow any legacy permission.** Not recommended in this phase. Requires a separate approval and a later review.

## 10. Recommended rollout

1. Approve step 1 of section 9 only: synchronize the nine codenames into the persistent database with a verified backup and no grants.
2. Repeat this read-only assessment after the sync. Expect every total to remain unchanged, because no grant references the new codes.
3. For a chosen role, run the in-memory projection with that role's exact grants. Approve the role grant only if the projected visibility matches the business decision.
4. Pilot with one role in one company, keeping legacy grants active. Monitor for unexpected visibility.
5. Consider deactivating legacy permissions only after a full release cycle of the pilot, under a separate approval.
6. Rollback at each step is by revoking the added grant. No record changes.

## 11. Limitations

- One company, five memberships, four employees. Not representative of a larger tenant mix.
- Enforcement is per session, not by database role (section 2.4).
- The old-version comparison runs the pre-change code on the current database state. It does not reconstruct the pre-change database.
- Pre-flight and write-probe evidence is recorded here. A full before-and-after row diff was not taken.
- Scoped codenames were not synchronized, so scoped behavior is evaluated in memory only.

## 12. Artifacts

- Command: `backend/apps/authorization/management/commands/hrms_scope_impact.py` (repository).
- Read-only overlay, oracle runner and projection: kept outside the repository in the session scratch folder. They contain no credential values.
- Pre-change snapshot for the oracle: `git archive d79a90b backend plugins`, extracted to the scratch folder.
