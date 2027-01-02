from pulse_plugin_sdk import PluginNotificationEvent


NOTIFICATION_EVENTS = (
    # HRMS · Leave
    PluginNotificationEvent(
        "hrms.leave.approval_requested",
        "Leave approval requests",
        "An employee applied for leave and it needs a decision.",
        email=True, permission="hrms.leave.decide",
    ),
    PluginNotificationEvent(
        "hrms.leave.decided",
        "Your leave decisions",
        "Your leave request was approved or rejected.",
        email=True, mandatory=True, permission="hrms.leave.request",
    ),
    PluginNotificationEvent(
        "hrms.leave.cancelled",
        "Your leave cancelled",
        "HR cancelled one of your approved leave requests.",
        email=True, mandatory=True, permission="hrms.leave.request",
    ),
    PluginNotificationEvent(
        "hrms.leave.withdrawn",
        "Leave requests withdrawn",
        "An employee withdrew a pending leave request.",
        permission="hrms.leave.view",
    ),
    PluginNotificationEvent(
        "hrms.leave.team_update",
        "Team leave updates",
        "Leave activity of employees who chose you as their manager.",
        permission="hrms.leave.view",
    ),
    # HRMS · Attendance, employees, holidays
    PluginNotificationEvent(
        "hrms.attendance.corrected",
        "Attendance corrections",
        "HR corrected one of your attendance records.",
        mandatory=True, permission="hrms.attendance.view",
    ),
    PluginNotificationEvent(
        "hrms.employee.manager_assigned",
        "Reporting manager changes",
        "You got a new reporting manager or a new direct report.",
        permission="hrms.leave.view",
    ),
    PluginNotificationEvent(
        "hrms.holiday.announced",
        "Holiday announcements",
        "A company holiday was added or changed.",
        permission="hrms.holiday.view",
    ),
)
