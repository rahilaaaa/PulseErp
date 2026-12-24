"""Read-only API probe for the Phase 4 core-authorization QA accounts.

Logs in as each synthetic account, refreshes into the company, then prints HTTP status codes for
the GET endpoints that Phase 4 guards. Only GET requests are sent to resources. The only POSTs are the
same login, CSRF and token-refresh calls the Phase 3C probe makes.

Environment:
  PULSE_QA_PASSWORD   shared QA password (required, never stored in this file)
  PULSE_QA_API_BASE   default http://localhost:8100/api
  PULSE_QA_ALPHA_ID   company id of QA Phase4 Alpha (default 3, as created by the seed)
  PULSE_QA_BETA_ID    company id of QA Phase4 Beta  (default 4)
"""
import http.cookiejar
import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("PULSE_QA_API_BASE", "http://localhost:8100/api").rstrip("/")
ORIGIN = os.environ.get("PULSE_QA_ORIGIN", "http://localhost:5180")
PASSWORD = os.environ.get("PULSE_QA_PASSWORD", "")
ALPHA = int(os.environ.get("PULSE_QA_ALPHA_ID", "3"))
BETA = int(os.environ.get("PULSE_QA_BETA_ID", "4"))
if len(PASSWORD) < 12:
    raise SystemExit("Set PULSE_QA_PASSWORD (12 or more characters).")

ENDPOINTS = {
    "billing": "billing/subscriptions/",
    "profile": "companies/profile/",
    "roles": "authorization/roles/",
    "perm-cat": "authorization/permissions/",
    "members": "memberships/members/",
    "pm-projects": "plugins/project-management/projects/",
    "hrms-emp": "plugins/hrms/employees/",
}

# (account, company id, expectation note). Expectations are documentation only; the probe prints facts.
ACCOUNTS = [
    ("p4-owner", ALPHA, "owner: all"),
    ("p4-billing-read", ALPHA, "billing.view only"),
    ("p4-billing-read", BETA, "no billing in Beta (cross-company)"),
    ("p4-billing-manage", ALPHA, "billing.manage only: no history"),
    ("p4-billing-both", ALPHA, "combined billing"),
    ("p4-no-billing", ALPHA, "no billing"),
    ("p4-custom-billing", ALPHA, "custom role Finance Ops (view)"),
    ("p4-custom-billing-2", ALPHA, "same custom role, second holder"),
    ("p4-details-view", ALPHA, "company.settings.view"),
    ("p4-settings-update", ALPHA, "company.settings.update only"),
    ("p4-role-manager", ALPHA, "role management, no billing"),
    ("p4-pm-member", ALPHA, "Project Management member"),
    ("p4-legacy-admin", ALPHA, "legacy ADMIN, transition role"),
    ("p4-beta-owner", BETA, "owner in Beta"),
    ("p4-beta-billing", BETA, "billing in Beta"),
    ("p4-beta-legacy-admin", BETA, "legacy ADMIN in Beta"),
    # Existing HRMS personas from the Phase 3C seed (company 1 = QA Acme).
    ("qa-company-reader", 1, "HRMS company reader"),
    ("qa-own-employee", 1, "HRMS own employee"),
]


def call(opener, url, method="GET", body=None, token=None, csrf=None):
    headers = {"Origin": ORIGIN, "Referer": ORIGIN + "/", "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if csrf:
        headers["X-CSRFToken"] = csrf
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, method=method, headers=headers, data=data)
    try:
        with opener.open(request) as response:
            raw = response.read()
            if raw and response.headers.get_content_type() == "application/json":
                return response.status, json.loads(raw)
            return response.status, {}
    except urllib.error.HTTPError as error:
        return error.code, {}


def login(email, company_id):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    call(opener, f"{BASE}/accounts/csrf/")
    csrf = next((c.value for c in jar if c.name == "csrftoken"), None)
    status, _ = call(opener, f"{BASE}/accounts/login/", "POST", {"email": email, "password": PASSWORD}, csrf=csrf)
    if status != 200:
        return None, f"login {status}"
    csrf = next((c.value for c in jar if c.name == "csrftoken"), None)
    status, data = call(opener, f"{BASE}/accounts/token/refresh/", "POST", {"company_id": company_id}, csrf=csrf)
    if status != 200:
        return None, f"refresh {status}"
    return (opener, data["access"]), None


def main():
    header = "account@company".ljust(40) + " ".join(f"{key:>11}" for key in ENDPOINTS)
    print(header)
    for account, company_id, note in ACCOUNTS:
        email = f"{account}@qa.invalid"
        label = f"{account}@{company_id}"
        session, problem = login(email, company_id)
        if session is None:
            print(label.ljust(40), problem, f"({note})")
            continue
        opener, token = session
        cells = [str(call(opener, f"{BASE}/{path}", token=token)[0]) for path in ENDPOINTS.values()]
        print(label.ljust(40) + " ".join(f"{cell:>11}" for cell in cells), f"({note})")


if __name__ == "__main__":
    main()
