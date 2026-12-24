from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    label: str
    module: str
    description: str
    email: bool = False
    mandatory: bool = False
    permission: str | None = None
    platform: bool = False


EVENTS = {
    "project_management.submission.awaiting_review": Event(
        "Work awaiting review", "project_management",
        "An employee submitted work for your review.",
        permission="project_management.submissions.review",
    ),
    "project_management.submission.resubmitted": Event(
        "Resubmitted work", "project_management",
        "An employee resubmitted work after changes were requested.",
        permission="project_management.submissions.review",
    ),
    "project_management.submission.approved": Event(
        "Work approved", "project_management",
        "A reviewer approved your submitted work.",
        permission="project_management.submissions.create",
    ),
    "project_management.submission.changes_requested": Event(
        "Changes requested", "project_management",
        "A reviewer asked for changes to your submitted work.",
        email=True, mandatory=True, permission="project_management.submissions.create",
    ),
    "project_management.reviewer.reassigned": Event(
        "Reviewer changes", "project_management",
        "You were assigned as, or removed as, reviewer of a task.",
        permission="project_management.submissions.review",
    ),
    "project_management.task.assigned": Event(
        "Task assignments", "project_management",
        "A task was assigned to you.",
        permission="project_management.tasks.view_own",
    ),
    "project_management.task.reassigned": Event(
        "Task reassignments", "project_management",
        "A task you were working on was reassigned.",
        permission="project_management.tasks.view_own",
    ),
    "project_management.task.completed": Event(
        "Completed tasks", "project_management",
        "A task you are involved in was completed.",
        permission="project_management.tasks.view_own",
    ),
    "project_management.task.due_soon": Event(
        "Upcoming deadlines", "project_management",
        "A task assigned to you is due soon.",
        permission="project_management.tasks.view_own",
    ),
    "project_management.task.overdue": Event(
        "Overdue tasks", "project_management",
        "A task assigned to you is past its due date.",
        permission="project_management.tasks.view_own",
    ),
    "project_management.task.commented": Event(
        "Task comments", "project_management",
        "Someone commented on a task you are involved in.",
        permission="project_management.comments.view",
    ),
    # HRMS · Leave
    "hrms.leave.approval_requested": Event(
        "Leave approval requests", "hrms",
        "An employee applied for leave and it needs a decision.",
        email=True, permission="hrms.leave.decide",
    ),
    "hrms.leave.decided": Event(
        "Your leave decisions", "hrms",
        "Your leave request was approved or rejected.",
        email=True, mandatory=True, permission="hrms.leave.request",
    ),
    "hrms.leave.cancelled": Event(
        "Your leave cancelled", "hrms",
        "HR cancelled one of your approved leave requests.",
        email=True, mandatory=True, permission="hrms.leave.request",
    ),
    "hrms.leave.withdrawn": Event(
        "Leave requests withdrawn", "hrms",
        "An employee withdrew a pending leave request.",
        permission="hrms.leave.view",
    ),
    "hrms.leave.team_update": Event(
        "Team leave updates", "hrms",
        "Leave activity of employees who chose you as their manager.",
        permission="hrms.leave.view",
    ),
    # HRMS · Attendance, employees, holidays
    "hrms.attendance.corrected": Event(
        "Attendance corrections", "hrms",
        "HR corrected one of your attendance records.",
        mandatory=True, permission="hrms.attendance.view",
    ),
    "hrms.employee.manager_assigned": Event(
        "Reporting manager changes", "hrms",
        "You got a new reporting manager or a new direct report.",
        permission="hrms.leave.view",
    ),
    "hrms.holiday.announced": Event(
        "Holiday announcements", "hrms",
        "A company holiday was added or changed.",
        permission="hrms.holiday.view",
    ),
    # Users & roles
    "users.invitation_accepted": Event(
        "Invitations accepted", "core",
        "Someone you invited joined the company.",
        permission="membership.invite",
    ),
    "users.roles_changed": Event(
        "Your role changes", "core",
        "Your roles in a company changed.",
        mandatory=True,
    ),
    "users.membership_status": Event(
        "Your access changes", "core",
        "Your company access was suspended or restored.",
        email=True, mandatory=True,
    ),
    # Company
    "company.status_changed": Event(
        "Company status", "core",
        "The company was suspended or reactivated by Pulse.",
        email=True, mandatory=True, permission="company.settings.update",
    ),
    # Billing
    "billing.payment": Event(
        "Payments and renewals", "billing",
        "A subscription payment succeeded or a subscription renewed.",
        email=True, permission="billing.manage",
    ),
    "billing.problem": Event(
        "Billing problems", "billing",
        "A payment failed, or a subscription is expiring, expired or cancelled.",
        email=True, mandatory=True, permission="billing.manage",
    ),
    # Modules
    "modules.changed": Event(
        "Module changes", "core",
        "A module was installed, enabled, disabled or uninstalled.",
        permission="modules.configure",
    ),
    # Platform Admin
    "platform.company_registered": Event(
        "New companies", "platform",
        "A new company finished onboarding.",
        platform=True,
    ),
    "platform.payment_failed": Event(
        "Failed payments", "platform",
        "A company's subscription payment failed.",
        email=True, platform=True,
    ),
    "platform.webhook_failed": Event(
        "Failed webhooks", "platform",
        "A payment webhook could not be processed.",
        email=True, platform=True,
    ),
}
