"""Canonical permission catalog and presentation metadata.

Permission categories are presentation metadata only. Authorization decisions
continue to use permission codenames.
"""


CORE_PERMISSION_CATEGORIES = {
    "dashboard": {"label": "Dashboard", "order": 10},
    "company": {"label": "Company", "order": 20},
    "users": {"label": "Users & Memberships", "order": 30},
    "invitations": {"label": "Invitations", "order": 40},
    "roles": {"label": "Roles & Permissions", "order": 50},
    "modules": {"label": "Modules", "order": 60},
    "billing": {"label": "Billing", "order": 70},
    "dashboards": {"label": "Dashboards", "order": 80},
    "audit": {"label": "Audit", "order": 90},
    "custom_entities": {"label": "Custom Entities", "order": 100},
    "notifications": {"label": "Notifications", "order": 110},
}

# Core permission categories are explicit so category metadata cannot grant
# access and so similarly named permissions do not get grouped accidentally.
CORE_PERMISSION_CATEGORY_BY_CODENAME = {
    "dashboard.view": "dashboard",
    "company.view": "company",
    "company.update": "company",
    "company.settings.view": "company",
    "company.settings.update": "company",
    "company.logo.update": "company",
    "membership.view": "users",
    "membership.invite": "invitations",
    "membership.update": "users",
    "membership.remove": "users",
    "people.view": "users",
    "people.create": "users",
    "people.update": "users",
    "people.deactivate": "users",
    "users.view": "users",
    "users.view_details": "users",
    "users.invite": "users",
    "users.update": "users",
    "users.deactivate": "users",
    "users.reactivate": "users",
    "users.remove": "users",
    "users.assign_roles": "users",
    "invitations.view": "invitations",
    "invitations.resend": "invitations",
    "invitations.revoke": "invitations",
    "roles.view": "roles",
    "roles.manage": "roles",
    "roles.create": "roles",
    "roles.update": "roles",
    "roles.delete": "roles",
    "roles.assign": "roles",
    "roles.permissions.view": "roles",
    "roles.permissions.update": "roles",
    "modules.view": "modules",
    "modules.install": "modules",
    "modules.configure": "modules",
    "modules.uninstall": "modules",
    "billing.view": "billing",
    "billing.manage": "billing",
    "billing.create": "billing",
    "dashboards.view": "dashboards",
    "dashboards.manage": "dashboards",
    "audit.view": "audit",
    "custom_entities.view": "custom_entities",
    "custom_entities.manage": "custom_entities",
    "custom_entities.create": "custom_entities",
    "custom_entities.update": "custom_entities",
    "custom_entities.delete": "custom_entities",
    "notifications.preferences.manage": "notifications",
}


# Canonical HRMS permission registry.  The plugin manifest imports this
# registry so permission names, labels, descriptions, and activation state
# cannot drift between the plugin and the Roles & Permissions catalog.
HRMS_PERMISSION_DEFINITIONS = (
    ("hrms.employee.view", "View employees (legacy)", "Temporary legacy employee read scope; use scoped view permissions for new roles.", True),
    ("hrms.employee.view_own", "View own employee", "View the active linked employee record.", True),
    ("hrms.employee.view_team", "View team employees", "View current direct reports.", True),
    ("hrms.employee.view_all", "View all employees", "View company employee records.", True),
    ("hrms.employee.manage", "Manage employees", "Create and update HRMS employment records.", True),
    ("hrms.department.view", "View departments", "List HRMS departments.", True),
    ("hrms.department.manage", "Manage departments", "Create and update HRMS departments.", True),
    ("hrms.designation.view", "View designations", "List HRMS designations.", True),
    ("hrms.designation.manage", "Manage designations", "Create and update HRMS designations.", True),
    ("hrms.attendance.view", "View attendance (legacy)", "Temporary legacy attendance read scope; use scoped view permissions for new roles.", True),
    ("hrms.attendance.view_own", "View own attendance", "View attendance of the active linked employee.", True),
    ("hrms.attendance.view_team", "View team attendance", "View attendance of current direct reports.", True),
    ("hrms.attendance.view_all", "View all attendance", "View company attendance records.", True),
    ("hrms.attendance.check_in", "Check in", "Record the caller's attendance check-in.", True),
    ("hrms.attendance.check_out", "Check out", "Record the caller's attendance check-out.", True),
    ("hrms.attendance.manage", "Manage attendance", "Manage company attendance records.", True),
    ("hrms.leave.view", "View leave (legacy)", "Temporary legacy leave read scope; use scoped view permissions for new roles.", True),
    ("hrms.leave.view_own", "View own leave", "View leave of the active linked employee.", True),
    ("hrms.leave.view_team", "View team leave", "View leave of current direct reports.", True),
    ("hrms.leave.view_all", "View all leave", "View company leave records.", True),
    ("hrms.leave.request", "Request leave", "Create a leave request for the caller.", True),
    ("hrms.leave.decide", "Decide leave requests", "Approve or reject leave requests.", True),
    ("hrms.leave.manage", "Manage leave", "Manage leave settings and policies.", True),
    ("hrms.holiday.view", "View holidays", "View company holidays.", True),
    ("hrms.holiday.manage", "Manage holidays", "Create and update company holidays.", True),
    # Future HRMS capabilities remain registered but inactive.
    ("hrms.activation.view", "View HRMS activation", "View HRMS setup and feature readiness.", False),
    ("hrms.activation.manage", "Manage HRMS activation", "Configure and activate HRMS features.", False),
    ("hrms.location.manage", "Manage locations", "Manage HRMS work locations.", False),
    ("hrms.reporting.manage", "Manage reporting", "Manage employment reporting relationships.", False),
    ("hrms.attendance.correction.approve", "Approve attendance corrections", "Approve in-scope attendance corrections.", False),
    ("hrms.documents.view", "View employee documents", "View authorized employee documents.", False),
    ("hrms.documents.manage", "Manage employee documents", "Manage employee document records.", False),
    ("hrms.compensation.view", "View compensation", "View authorized compensation information.", False),
    ("hrms.compensation.own.view", "View own compensation", "View the caller's own compensation information.", False),
    ("hrms.compensation.manage", "Manage compensation", "Manage employee compensation.", False),
    ("hrms.shift.view", "View shifts", "View advanced shift configuration.", False),
    ("hrms.shift.manage", "Manage shifts", "Manage advanced shift configuration.", False),
    ("hrms.payroll.view", "View payroll", "View authorized payroll data.", False),
    ("hrms.payroll.manage", "Manage payroll", "Manage payroll settings.", False),
    ("hrms.payroll.calculate", "Calculate payroll", "Calculate payroll runs.", False),
    ("hrms.payroll.approve", "Approve payroll", "Approve submitted payroll runs.", False),
    ("hrms.payroll.finalize", "Finalize payroll", "Finalize approved payroll runs.", False),
    ("hrms.payroll.reverse", "Reverse payroll", "Reverse finalized payroll runs.", False),
    ("hrms.payroll.payment_status", "Update payroll payment status", "Record payroll payment status.", False),
    ("hrms.payroll.payslip.view", "View payslips", "View authorized payslips.", False),
    ("hrms.payroll.payslip.own", "View own payslips", "View the caller's own finalized payslips.", False),
    ("hrms.documents.sensitive.view", "View sensitive documents", "View sensitive identity documents.", False),
    ("hrms.attendance.evidence.view", "View attendance evidence", "View sensitive attendance verification evidence.", False),
)

HRMS_PERMISSION_CATEGORY_BY_CODENAME = {
    definition[0]: f"hrms_{definition[0].split('.')[1]}"
    for definition in HRMS_PERMISSION_DEFINITIONS
}

HRMS_PERMISSION_CATEGORY_LABELS = {
    "hrms_employee": "HRMS · Employee",
    "hrms_department": "HRMS · Department",
    "hrms_designation": "HRMS · Designation",
    "hrms_attendance": "HRMS · Attendance",
    "hrms_leave": "HRMS · Leave",
    "hrms_holiday": "HRMS · Holidays",
    "hrms_activation": "HRMS · Activation",
    "hrms_location": "HRMS · Location",
    "hrms_reporting": "HRMS · Reporting",
    "hrms_documents": "HRMS · Documents",
    "hrms_compensation": "HRMS · Compensation",
    "hrms_shift": "HRMS · Shifts",
    "hrms_payroll": "HRMS · Payroll",
}


COMPANY_PERMISSIONS = [
    ("company.view", "Read the company and workspace bootstrap.", None),
    ("company.update", "Update the company display name and timezone.", None),
    ("membership.view", "List company memberships.", None),
    ("membership.invite", "Create, resend, and revoke invitations.", None),
    ("membership.update", "Suspend or reactivate a membership.", None),
    ("membership.remove", "Remove a membership.", None),
    ("people.view", "List people in the company.", None),
    ("people.create", "Create a person.", None),
    ("people.update", "Update a person.", None),
    ("people.deactivate", "Set a person inactive.", None),
    ("hrms.department.view", "List HRMS departments.", "hrms"),
    ("hrms.department.manage", "Create and update HRMS departments.", "hrms"),
    ("roles.view", "List roles and their permissions.", None),
    ("roles.manage", "Create roles, edit permissions, and assign roles.", None),
    ("modules.view", "View the module catalog and installation state.", None),
    ("modules.install", "Install and retry a module.", None),
    ("modules.configure", "Update module installation config.", None),
    ("modules.uninstall", "Mark a module uninstalled without deleting its business rows.", None),
    ("billing.view", "View company subscriptions and payment history.", None),
    ("billing.manage", "Start, renew and cancel subscriptions and make payments.", None),
    ("billing.create", "Start new module subscriptions.", None),
    ("dashboards.view", "View the dashboard assigned to the caller.", None),
    ("dashboards.manage", "Edit and publish role dashboards.", None),
    ("audit.view", "Read the company audit log.", None),
    ("custom_entities.manage", "Create and archive custom entities and their fields.", None),
    ("custom_entities.view", "List and view custom entity records.", None),
    ("custom_entities.create", "Create custom entity records.", None),
    ("custom_entities.update", "Update custom entity records.", None),
    ("custom_entities.delete", "Archive custom entity records.", None),
    *[
        (codename, description, "hrms")
        for codename, _name, description, _is_active
        in HRMS_PERMISSION_DEFINITIONS
    ],
    ("parties.view", "View external parties.", None),
    ("parties.manage", "Create and update external parties.", None),
    ("crm.view", "View CRM leads and accounts.", "crm"),
    ("crm.manage", "Create and convert CRM leads and accounts.", "crm"),
    ("commerce.view", "View commerce products and orders.", "commerce"),
    ("commerce.manage", "Create commerce products and orders.", "commerce"),
]

RESTRICTED_COMPANY_PERMISSION_CODES = frozenset(
    {
        "hrms.compensation.view",
        "hrms.compensation.manage",
        "hrms.payroll.view",
        "hrms.payroll.calculate",
        "hrms.payroll.approve",
        "hrms.payroll.finalize",
        "hrms.payroll.reverse",
        "hrms.payroll.payment_status",
        "hrms.payroll.payslip.view",
        "hrms.documents.sensitive.view",
        "hrms.attendance.evidence.view",
    }
)

HR_MANAGER = (
    "company.view",
    "membership.view",
    "membership.invite",
    "people.view",
    "people.create",
    "people.update",
    "people.deactivate",
    "hrms.department.view",
    "hrms.department.manage",
    "hrms.leave.view",
    "hrms.leave.request",
    "hrms.leave.decide",
    "hrms.employee.view",
    "hrms.employee.manage",
    "hrms.designation.view",
    "hrms.designation.manage",
    "hrms.attendance.view",
    "hrms.attendance.manage",
    "hrms.holiday.view",
    "hrms.holiday.manage",
    "dashboards.view",
)
DEPARTMENT_MANAGER = (
    "company.view",
    "people.view",
    "people.update",
    "hrms.department.view",
    "hrms.leave.view",
    "hrms.employee.view",
    "hrms.attendance.view",
    "dashboards.view",
)
EMPLOYEE = (
    "company.view",
    "people.view",
    "dashboards.view",
    "hrms.attendance.view",
    "hrms.leave.view",
    "hrms.leave.request",
    "hrms.attendance.check_in",
    "hrms.attendance.check_out",
)

ROLE_TEMPLATES = [
    ("owner", "Owner", "Every company permission. This role cannot be removed while it is the last owner.", True, None),
    ("administrator", "Administrator", "Every company permission. This role is not the protected owner.", False, None),
    ("hr_manager", "HR Manager", "People, invitations, and leave decisions.", False, HR_MANAGER),
    ("department_manager", "Department Manager", "People and team views. Leave is approved by HR.", False, DEPARTMENT_MANAGER),
    ("employee", "Employee", "Workspace view and the caller's own leave requests.", False, EMPLOYEE),
]

NAV_CATALOG = [
    ("dashboard", "Dashboard", "company.view", None),
    ("users", "User Management", "membership.view", None),
    ("organization", "Organization", "hrms.department.view", "hrms"),
    ("roles", "Roles & Permissions", "roles.view", None),
    ("studio", "Dashboard Studio", "dashboards.manage", None),
    ("modules", "Module Management", "modules.view", None),
    ("settings", "Company Settings", "company.settings.update", None),
    ("custom-entities", "Custom Records", "custom_entities.view", None),
    ("audit", "Audit Logs", "audit.view", None),
    ("hrms", "HRMS", "hrms.leave.view", "hrms"),
    ("parties", "Parties", "parties.view", None),
    ("crm", "CRM", "crm.view", "crm"),
    ("commerce", "Commerce", "commerce.view", "commerce"),
]

PLATFORM_PERMISSIONS = [
    ("platform.companies.view", "View companies, lifecycle, and usage summaries."),
    ("platform.companies.manage", "Suspend, reactivate, and close companies."),
    ("platform.users.view", "View global user and membership metrics."),
    ("platform.users.manage", "Create and update platform users and permission grants."),
    ("platform.billing.view", "View subscriptions, invoices, payments, refunds, and revenue."),
    ("platform.billing.manage", "Execute refunds."),
    ("platform.modules.manage", "View module adoption and manage the catalog."),
    ("platform.operations.view", "View failed webhooks, failed tasks, and health."),
    ("platform.audit.view", "View platform audit logs."),
]


def get_permission_category(permission):
    """Return presentation category without affecting authorization."""
    if permission.source == "core" and permission.module_key == "core":
        return CORE_PERMISSION_CATEGORY_BY_CODENAME.get(
            permission.codename,
            "other",
        )
    if permission.module_key == "hrms":
        return HRMS_PERMISSION_CATEGORY_BY_CODENAME.get(
            permission.codename,
            "hrms",
        )

    return permission.module_key


def get_permission_category_label(permission):
    """Return the display label for a permission's presentation category."""
    category = get_permission_category(permission)
    metadata = {
        **CORE_PERMISSION_CATEGORIES,
        **HRMS_PERMISSION_CATEGORY_LABELS,
    }.get(
        category,
        {"label": category.replace("_", " ").title()},
    )
    if isinstance(metadata, dict):
        return metadata["label"]
    return metadata
