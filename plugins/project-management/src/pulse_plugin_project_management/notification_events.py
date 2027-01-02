from pulse_plugin_sdk import PluginNotificationEvent


NOTIFICATION_EVENTS = (
    PluginNotificationEvent(
        "project_management.submission.awaiting_review",
        "Work awaiting review",
        "An employee submitted work for your review.",
        permission="project_management.submissions.review",
    ),
    PluginNotificationEvent(
        "project_management.submission.resubmitted",
        "Resubmitted work",
        "An employee resubmitted work after changes were requested.",
        permission="project_management.submissions.review",
    ),
    PluginNotificationEvent(
        "project_management.submission.approved",
        "Work approved",
        "A reviewer approved your submitted work.",
        permission="project_management.submissions.create",
    ),
    PluginNotificationEvent(
        "project_management.submission.changes_requested",
        "Changes requested",
        "A reviewer asked for changes to your submitted work.",
        email=True, mandatory=True, permission="project_management.submissions.create",
    ),
    PluginNotificationEvent(
        "project_management.reviewer.reassigned",
        "Reviewer changes",
        "You were assigned as, or removed as, reviewer of a task.",
        permission="project_management.submissions.review",
    ),
    PluginNotificationEvent(
        "project_management.task.assigned",
        "Task assignments",
        "A task was assigned to you.",
        permission="project_management.tasks.view_own",
    ),
    PluginNotificationEvent(
        "project_management.task.reassigned",
        "Task reassignments",
        "A task you were working on was reassigned.",
        permission="project_management.tasks.view_own",
    ),
    PluginNotificationEvent(
        "project_management.task.completed",
        "Completed tasks",
        "A task you are involved in was completed.",
        permission="project_management.tasks.view_own",
    ),
    PluginNotificationEvent(
        "project_management.task.due_soon",
        "Upcoming deadlines",
        "A task assigned to you is due soon.",
        permission="project_management.tasks.view_own",
    ),
    PluginNotificationEvent(
        "project_management.task.overdue",
        "Overdue tasks",
        "A task assigned to you is past its due date.",
        permission="project_management.tasks.view_own",
    ),
    PluginNotificationEvent(
        "project_management.task.commented",
        "Task comments",
        "Someone commented on a task you are involved in.",
        permission="project_management.comments.view",
    ),
)
