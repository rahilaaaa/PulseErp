# Phase 4 core-authorization QA environment

Disposable environment for Phase 4. Uses only `pulse_qa_*` databases. The persistent database is never
named, connected to, migrated or synchronized by these scripts.

## Files

| File | Purpose |
|---|---|
| `seed_phase4_core.py` | Idempotent synthetic companies, roles and `p4-*@qa.invalid` accounts |
| `gate_scenarios.py` | Deployment-gate scenarios on a separate disposable database (`pulse_qa_phase4_gate`) |
| `probe_phase4_core.py` | Read-only API probe. GET requests only, plus the standard login and token refresh |
| `../hrms-phase3c/seed_qa.py` | Existing HRMS personas (`qa-*@qa.invalid`), reused |

## Password

The QA password is never stored in the repository. It lives in a file outside the repository:

- `<user profile>/.pulse-qa/phase4.env` (one line, `PULSE_QA_PASSWORD=...`; the user profile folder is outside the repository)

To use your own password instead, set `PULSE_QA_PASSWORD` yourself (12 or more characters) and rerun
the seeds. The seeds reset the password for every QA account they manage.

## Environment variables

```
PULSE_QA_DATABASE_NAME=pulse_qa_phase4_core
PULSE_QA_CONFIRM_DATABASE=pulse_qa_phase4_core
DJANGO_SETTINGS_MODULE=qa_settings
PYTHONPATH=<repo>/scripts/qa/hrms-phase3c;<repo>/backend
```

## Staged flow (reproduces the pre-deployment database, then deploys)

Run from the repository root. `PY` is the project virtualenv interpreter.

1. Reverse Phase 4 migrations to the pre-deployment state:
   `manage.py migrate authorization 0005_remove_leave_decide_from_department_manager`
2. Register permissions: `manage.py seed_core_permissions` then `manage.py sync_plugin_permissions`
3. Seed: `manage.py shell -c "exec(open('scripts/qa/hrms-phase3c/seed_qa.py').read())"` and then
   `exec(open('scripts/qa/phase4-core/seed_phase4_core.py').read())`
4. Provision every QA company: `provision_company_system_roles(company=c)` for each company.
5. Emulate the pre-Phase 4 protected role by removing the two billing grants from `company-admin`.
6. Deploy: `manage.py migrate`. Migration 0006 adds the grants; migration 0007 transitions the legacy
   ADMIN memberships and then runs the embedded gate. If the gate fails, `migrate` stops and the database
   stays at the last successful migration (0006 applied, 0007 not).
7. Verify: `manage.py verify_billing_authorization` must exit 0.

Result of this flow on `pulse_qa_phase4_core`: migrations applied, gate passed, verify exit 0.

## Gate scenarios

`gate_scenarios.py` runs on `pulse_qa_phase4_gate`. Eight checks: unprovisioned company blocks the
migration; migration completes after provisioning; verify passes; verify fails for a missing protected
grant, an incomplete legacy transition, a missing permission row and an inactive billing row; verify
passes again after restoration.

## Local run

- Backend: `manage.py runserver 127.0.0.1:8100 --noreload` with the QA variables above and
  `DJANGO_SETTINGS_MODULE=qa_settings`.
- Frontend: `VITE_API_BASE_URL=http://localhost:8100/api npx vite --host 127.0.0.1 --port 5180 --strictPort`
  from `frontend/`. The frontend `.env` file is not changed; the override is passed on the command line.
- Frontend origin `http://localhost:5180` is allowed by `qa_settings`.

## Synthetic login accounts

All accounts use the `@qa.invalid` domain and the QA password. Company names: `QA Phase4 Alpha`
(id 3) and `QA Phase4 Beta` (id 4). Log in at `http://localhost:5180`, then switch company where the
table says so.

| Account | Company | Effective access |
|---|---|---|
| `p4-owner@qa.invalid` | Alpha | Owner: all, including protected company-admin |
| `p4-billing-read@qa.invalid` | Alpha | `billing.view` only (role `p4-billing-viewer`) |
| `p4-billing-read@qa.invalid` | Beta | No billing (dashboard only) |
| `p4-billing-manage@qa.invalid` | Alpha | `billing.manage` only (no history) |
| `p4-billing-both@qa.invalid` | Alpha | Both billing permissions |
| `p4-no-billing@qa.invalid` | Alpha | Dashboard only |
| `p4-custom-billing@qa.invalid` | Alpha | Custom role "Finance Ops": `billing.view` |
| `p4-custom-billing-2@qa.invalid` | Alpha | Same custom role, second holder |
| `p4-details-view@qa.invalid` | Alpha | `company.settings.view` |
| `p4-settings-update@qa.invalid` | Alpha | `company.settings.update` only |
| `p4-role-manager@qa.invalid` | Alpha | Role and member management, no billing |
| `p4-pm-member@qa.invalid` | Alpha | Project Management member |
| `p4-delegator@qa.invalid` | Alpha | Role editing and member assignment; holds `billing.view`, not `billing.manage` (delegation scenarios) |
| `p4-inviter@qa.invalid` | Alpha | `users.invite`; holds `billing.view`, not `billing.manage` (invitation scenarios) |
| `p4-legacy-admin@qa.invalid` | Alpha | Legacy ADMIN with transition role (billing) |
| `p4-beta-owner@qa.invalid` | Beta | Owner |
| `p4-beta-billing@qa.invalid` | Beta | Billing grants |
| `p4-beta-legacy-admin@qa.invalid` | Beta | Legacy ADMIN with transition role (billing) |
| `qa-company-reader@qa.invalid` (3C) | QA Acme | HRMS company reader |
| `qa-own-employee@qa.invalid` (3C) | QA Acme | HRMS own employee |

System-role editing targets in Alpha: `legacy-admin` and `basic-member` (non-protected system roles)
and `company-admin` (protected).

## Re-seeding

`seed_phase4_core.py` is idempotent. The Phase 3C seed now closes an older open attendance sample for its synthetic Ace persona before creating today's sample, so it can be rerun across dates; that correction has not been executed in this continuation session. Rerunning the Phase 4 seed alone resets the passwords and role assignments of the `p4-*` accounts.

Delegation scenarios change role permissions and memberships in `QA Phase4 Alpha`. To return to the seeded state, rerun `seed_phase4_core.py` after the scenario run.

## Probe

```
PULSE_QA_API_BASE=http://127.0.0.1:8100/api python scripts/qa/phase4-core/probe_phase4_core.py
```

Run it with `PULSE_QA_PASSWORD` set (for example by sourcing the password file above).
