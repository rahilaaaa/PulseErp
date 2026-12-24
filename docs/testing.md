# Backend regression testing

Run the complete Django regression suite from `backend` with:

```powershell
..\.venv\Scripts\python.exe manage.py test . pulse_plugin_project_management.tests --noinput
```

This uses Django's existing test runner once. The `.` label discovers core backend tests, including the HRMS regression tests that currently live under `backend/apps/company_modules/tests/` and `backend/apps/authorization/tests/`. HRMS has no separate test package under `plugins/hrms/src/pulse_plugin_hrms/`. The Project Management label explicitly discovers the plugin suite under `plugins/project-management/src/pulse_plugin_project_management/tests/`, which is outside Django's default `backend` discovery root but importable through the installed plugin package.

The labels are disjoint, so a test is not executed twice. Do not add a second command for the HRMS tests: they are already included in `.`.

## Current discovered counts

The current suite contains 427 tests:

| Component | Test cases | Discovery location |
| --- | ---: | --- |
| Core backend, excluding HRMS-specific cases | 325 | `backend` |
| HRMS-specific regression cases | 70 | Within core discovery: nine `test_hrms_*.py` modules across `apps.company_modules` and `apps.authorization` |
| Project Management plugin | 32 | Explicit plugin package label (Phase 3 submission coverage included) |
| **Unified regression suite** | **427** | Core discovery plus Project Management |

The HRMS count is classified from test IDs containing `test_hrms_`; it is a subset of the core discovery count, not an additional suite to append to the command.
