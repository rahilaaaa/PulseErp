# Phase 4 Pre-Implementation Authorization Assessment (persistent database)

Written for: maintainers deciding the Phase 4 authorization changes and the approvals they need.
Date of inspection: 2026-12-22. Branch `feat/project-management`, HEAD `1a064db`.

## 0. Summary

- Strictly read-only inspection of the persistent database `pulse`. Every connection ran in a server-enforced read-only session (`default_transaction_read_only = on`). No migration, permission synchronization, role or grant change, membership change, or write-capable command was run.
- Data is small: 1 company, 5 active memberships (1 owner, 4 members), 4 custom roles and 1 protected system role.
- **No billing permission rows exist** (`billing.view`, `billing.manage`). A permission-only billing check would deny the current owner. This is the single access-loss risk found.
- **No company-level administration rows exist** for `company.update`, `company.logo.update`, `roles.manage`, `membership.invite` or `custom_entities.manage`. `OWNER_FLOOR` names exactly those codenames plus `billing.manage`. It is unused, so removing it has no runtime effect.
- **No admin memberships exist and no `legacy-admin` or `basic-member` role exists** in this database. Therefore billing and role-edit compatibility concerns for those roles have no effect on this data, though the code paths still exist.
- Company Details full-profile gating would remove access for 3 of 5 memberships (members whose custom roles do not hold `company.settings.view`). Workspace selection is not affected, because it uses a separate minimal identity object.
- Company-status notifications currently reach the owner only. Moving them to `company.settings.update` would add one recipient: the custom-role member who can already edit company settings.

## 1. Database safety

| Check | Result |
|---|---|
| Database name | `pulse` (from the root `.env`; credential values not printed) |
| Enforcement | `default_transaction_read_only = on` set through the connection options of the read-only overlay; verified by a query inside the probe, which asserted the setting before any read |
| Write probe | Rejected by the server in the earlier pass (`cannot execute UPDATE in a read-only transaction`); unchanged |
| Helpers used | `get_company_permissions` and `users_with_permission` (read-only), `.values`, `.count`, `.filter`, `.select_related`; no `save`, `create`, `update`, `delete` or bulk writes in the probe or the existing harness |
| Commands | `hrms_scope_impact` (read-only, verified by source review), inventory and projection scripts, oracle comparison |
| Output | Aggregate counts and digests only. No names, emails, employee data or membership identifiers in this report |

Limitation: read-only is enforced per session, not by a database role. A role with `SELECT` only would be stronger, but creating it changes the persistent database and needs approval.

## 2. Findings from the actual database

### 2.1 Permission rows

| Codename | Rows | Active rows | Source |
|---|---|---|---|
| `billing.view` | 0 | 0 | none |
| `billing.manage` | 0 | 0 | none |
| `company.update` | 0 | 0 | none |
| `company.logo.update` | 0 | 0 | none |
| `company.settings.view` | 1 | 1 | core |
| `company.settings.update` | 1 | 1 | core |
| `roles.manage` | 0 | 0 | none |
| `roles.view` | 1 | 1 | core |
| `roles.update` | 1 | 1 | core |
| `membership.invite` | 0 | 0 | none |
| `users.invite` | 1 | 1 | core |
| `custom_entities.manage` | 0 | 0 | none |

Billing or company codenames present in the database: `company.settings.update`, `company.settings.view` only.

### 2.2 Roles and grants

| Class | Roles | Grant rows (all codenames) | Tracked codes held |
|---|---|---|---|
| Protected system (`company-admin`) | 1 | 17 | `company.settings.update`, `company.settings.view`, `roles.update`, `roles.view`, `users.invite` |
| Unprotected system (`legacy-admin`, `basic-member`) | 0 | 0 | none (roles do not exist) |
| Custom | 4 | 111 | One custom role holds the same five codes; the other three hold none of the tracked codes |

Billing grants anywhere: **0**. Company-admin-type grants held by custom roles: one role, which is the only non-owner holder of `company.settings.update`.

### 2.3 Membership assignments

- Owner (1): protected role.
- Members (4): exactly one custom role each. No membership holds more than one role class.
- Legacy `admin` memberships: **0**. The legacy `ADMIN` role therefore has no effect on this data.
- Protected-role holders who are not owners: **0**.

### 2.4 Billing authorization

| Transition (permission-only model, no fallback) | Memberships |
|---|---|
| Owner: allowed → denied (for `billing.view` and `billing.manage`, because the rows do not exist) | 1 |
| Members: denied → denied | 4 |
| Any expansion | 0 |

After the rows are created and granted to the protected role, the owner stays allowed and the result is zero loss and zero expansion on this data.

### 2.5 Billing notification recipients

- Companies: 1. Billing recipients per company: 1 (the owner, matched through the owner rule in `users_with_permission`). Companies without any billing recipient: 0.
- Active admin memberships not reached: 0 (there are no admins).
- The recipient set is therefore owners only, and it does not change once the grants in D2 are applied.

### 2.6 Company Details

| Measure | Count |
|---|---|
| Active members who can read the full profile today | 5 (all) |
| Members who keep full profile read under `company.settings.view` gating | 2 (owner and the custom-role member with `company.settings.view`) |
| Members who lose full profile read | 3 (all custom-role members without `company.settings.view`) |
| Members who can PATCH the profile (`company.settings.update`) | 2 (owner and one custom-role member) |
| Holders of `company.update` | 0 rows; notification recipients for company status = owner only |
| PATCH-capable members who do not receive company-status notifications today | 1 (the custom-role member) |

Fields exposed to every member today include business email, phone, address, website and timezone (`CompanyProfileSerializer`). Workspace selection does not use this endpoint.

### 2.7 Protected-role and system-role usage

- Protected role: assigned to 1 membership (the owner).
- Non-protected system roles: 0 rows. The UI rule difference (F7 in the plan) therefore has no current effect on this database.
- Custom roles: 4, with 4 memberships in total.

### 2.8 Phase 3 HRMS data (re-verified, unchanged)

See `docs/audits/hrms-persistent-authorization-impact.md`. Re-run results on 2026-12-22:

- `hrms_scope_impact`: `companies_scanned` 1, `memberships_scanned` 5, `unexpected_loss` 0, `unauthorized_expansion` 0, `unresolved` 0, `proposed_record_loss` 0, `proposed_record_expansion` 0, `missing_mapping` 1.
- Pre-change (`d79a90b`) and current oracle outputs: 5 of 5 identical per-membership digests, for both the employee and attendance scopes.
- Scoped HRMS codenames: 9 catalog rows missing from the database, as before.

## 3. Impact of each proposed change

Counts refer to the 5 active memberships in this database.

| # | Proposed change | Current behaviour | Proposed behaviour | Access loss | Unauthorized expansion | Affected memberships |
|---|---|---|---|---|---|---|
| C1 | Billing API uses effective permissions (`billing.view` for reads, `billing.manage` for writes) instead of the role name | Owner and ADMIN memberships pass the role-name guard; nobody else | Owner passes only if the rows exist and are granted | **1 (owner) if applied before C2** | 0 | 1 (before grants); 0 (after grants) |
| C2 | Billing nav and route gated on `billing.view`; mutating controls gated on `billing.manage` | Visible to every active member; the API returns 403 to members | Hidden from members | 0 | 0 | 4 members lose a page they can open but not use |
| C3 | Create `billing.view` and `billing.manage` core rows | Rows absent | Rows present, active | 0 | 0 | 0 (no grants yet) |
| C4 | Grant `billing.view` and `billing.manage` to `company-admin` (explicit administrative grant) | No billing grants anywhere | Protected role holds them | 0 | 0 | 1 (owner, already allowed by bypass) |
| C5 | Gate full `GET /companies/profile/` on `company.settings.view` | Any active member reads the full profile | Full profile needs `company.settings.view`; minimal identity stays available | **3** (members without the permission lose the page and contact/address fields) | 0 | 3 |
| C6 | Company Details nav and route gated on `company.settings.view` | Visible to all members | Hidden from members without the permission | 0 beyond C5 | 0 | 3 (same memberships as C5) |
| C7 | Company-status notifications use `company.settings.update` (replacing `company.update`) | Owner only (no `company.update` rows exist) | Owner plus PATCH-capable holders | 0 | **1** (custom-role member who can edit company settings) | 1 |
| C8 | Billing notifications keep `billing.manage` after C3 and C4 | Owner only | Owner only | 0 | 0 | 0 change |
| C9 | Protected-role permission edits blocked in both UI and API; system (non-protected) roles editable in both | API allows permission edits on non-protected system roles; UI blocks them | Consistent, `is_protected`-based | 0 on this data | 0 | 0 (no unprotected system roles exist) |
| C10 | Remove `OWNER_FLOOR` | Unused constant | Removed | 0 | 0 | 0 |
| C11 | Protected role keeps its current five tracked grants and gains billing grants only (C4); no `company.update`, `roles.manage`, `membership.invite`, `custom_entities.manage` rows are created | Five tracked grants | Five plus two billing grants | 0 | 0 | 1 (owner) |
| C12 | Codify the minimal identity contract (`active_company`: `id`, `name`, `role`) for all active members | Returned by the membership selection endpoint | Unchanged; now a tested contract | 0 | 0 | 5 (unchanged) |

## 4. Interpretation

- The billing change is safe only in this order: create rows (C3), grant them to the protected role (C4), then switch the guard (C1). Switching the guard first removes the owner's billing access on this data.
- Company Details gating (C5) is the only change that removes visibility on this data. It affects page access and contact/address fields. It does not affect workspace selection, navigation to other pages, or onboarding, because those use `active_company` and the onboarding endpoints.
- C7 is the only change that adds a recipient on this data. It is a policy decision, not a defect.
- Role-edit consistency (C9) and `OWNER_FLOOR` removal (C10) have no effect on this database.

## 5. Limitations

- One company and five memberships. Counts are not statistically meaningful, but the outcomes are deterministic for this data.
- The `legacy-admin` and `basic-member` roles that migration 0002 creates are absent here. The code does not show why. Other environments may have them, so the C9 and billing-compatibility rules must still be implemented.
- The recipient check uses the same `users_with_permission` helper as production code, so the result reflects current helper logic, not an independent model.
- Read-only is session-level (see section 1).

## 6. Artifacts

- Harness and probe: kept outside the repository (scratch assessment folder). Not committed.
- Re-run outputs: aggregate JSON, not committed.
