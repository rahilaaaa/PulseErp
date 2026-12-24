"""Read-only API probe for the Phase 3C QA accounts.

Logs in as each synthetic account, refreshes into the company, and prints HTTP status
codes and record counts for the HRMS read endpoints. Only GET requests are sent.

Environment:
  PULSE_QA_PASSWORD   shared QA password (required, never stored in this file)
  PULSE_QA_API_BASE   default http://localhost:8100/api
"""
import http.cookiejar
import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("PULSE_QA_API_BASE", "http://localhost:8100/api").rstrip("/")
ORIGIN = os.environ.get("PULSE_QA_ORIGIN", "http://localhost:5180")
PASSWORD = os.environ.get("PULSE_QA_PASSWORD", "")
if len(PASSWORD) < 12:
    raise SystemExit("Set PULSE_QA_PASSWORD (12 or more characters).")

ENDPOINTS = {
    "employees": "plugins/hrms/employees/",
    "attendance-me": "plugins/hrms/attendance/me/",
    "attendance": "plugins/hrms/attendance/",
    "leave": "plugins/hrms/leave/requests/",
    "approvals": "plugins/hrms/leave/approvals/?status=pending",
    "req-options": "plugins/hrms/leave/request-options/",
    "mgmt-options": "plugins/hrms/management-options/",
    "holidays": "plugins/hrms/holidays/",
}

# (account, company id). Company 1 = QA Acme, 2 = QA Beta.
ACCOUNTS = [
    ("qa-own-leave", 1), ("qa-own-attendance", 1), ("qa-own-employee", 1), ("qa-team-lead", 1),
    ("qa-company-reader", 1), ("qa-request-only", 1), ("qa-decision-only", 1), ("qa-action-attendance", 1),
    ("qa-manage-only", 1), ("qa-hr-manager", 1), ("qa-legacy-only", 1), ("qa-mixed", 1),
    ("qa-legacy-owner", 1), ("qa-missing-mapping", 1), ("qa-inactive-mapping", 1), ("qa-multi-role", 1),
    ("qa-switch-user", 1), ("qa-switch-user", 2),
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
            return response.status, (json.loads(raw) if raw and response.headers.get_content_type() == "application/json" else {})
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


def count(payload):
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        return len(payload["results"])
    return "-"


def main():
    print("account@company".ljust(34), " ".join(f"{key:>12}" for key in ENDPOINTS))
    for account, company_id in ACCOUNTS:
        email = f"{account}@qa.invalid"
        session, problem = login(email, company_id)
        label = f"{account}@{'Acme' if company_id == 1 else 'Beta'}"
        if session is None:
            print(label.ljust(34), problem)
            continue
        opener, token = session
        cells = []
        for key, path in ENDPOINTS.items():
            status, payload = call(opener, f"{BASE}/{path}", token=token)
            cells.append(f"{status}/{count(payload)}" if status == 200 else str(status))
        print(label.ljust(34), " ".join(f"{cell:>12}" for cell in cells))


if __name__ == "__main__":
    main()
