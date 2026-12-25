from pulse_plugin_sdk import PluginManifest, PluginPermission

from .notification_events import NOTIFICATION_EVENTS


_PERMISSIONS = (
    ("overview.view", "View project overview"),
    ("projects.view_own", "View projects where you are a member"),
    ("projects.view_all", "View all company projects"),
    ("projects.create", "Create projects"),
    ("projects.update", "Update projects"),
    ("projects.manage_assigned", "Manage projects assigned to you"),
    ("projects.manage_all", "Manage all company projects"),
    ("projects.change_status", "Change project status"),
    ("projects.complete", "Complete projects"),
    ("projects.archive", "Archive projects"),
    ("members.view", "View project members"),
    ("members.manage", "Manage project members"),
    ("tasks.view_own", "View assigned tasks"),
    ("tasks.view_project", "View tasks in authorized projects"),
    ("tasks.view_all", "View all company tasks"),
    ("tasks.create", "Create tasks"),
    ("tasks.update", "Update tasks"),
    ("tasks.assign", "Assign tasks"),
    ("tasks.reassign", "Reassign tasks"),
    ("tasks.update_own_status", "Update status of assigned tasks"),
    ("tasks.cancel", "Cancel tasks"),
    ("tasks.reopen", "Reopen tasks"),
    ("submissions.view_own", "View own task submissions"),
    ("submissions.view_project", "View submissions in authorized projects"),
    ("submissions.view_all", "View all company submissions"),
    ("submissions.create", "Create and submit task work"),
    ("submissions.submit_on_behalf", "Submit work on behalf of another member"),
    ("submissions.review", "Review task submissions"),
    ("policies.view", "View task submission policies"),
    ("policies.create", "Create task submission policies"),
    ("policies.update", "Update task submission policies"),
    ("policies.deactivate", "Deactivate task submission policies"),
    ("policies.assign", "Assign task submission policies"),
    ("attachments.upload", "Upload project task evidence"),
    ("attachments.view", "View project task evidence"),
    ("attachments.download", "Download project task evidence"),
    ("attachments.remove_draft", "Remove draft task evidence"),
    ("comments.view", "View project task comments"),
    ("comments.create", "Add project task comments"),
    ("comments.update_own", "Edit own project task comments"),
    ("comments.delete_own", "Delete own project task comments"),
    ("comments.moderate", "Moderate project task comments"),
    ("board.view", "View the task board"),
    ("calendar.view", "View project deadlines"),
    ("reports.view", "View project reports"),
    ("workload.view", "View employee workload"),
    ("activity.view", "View project activity"),
    ("settings.view", "View project settings"),
    ("settings.update", "Update project settings"),
)


class ProjectManagementPlugin:
    manifest = PluginManifest(
        key="project_management",
        name="Project Management",
        version="1.0.0",
        description="Company projects, tasks and work submissions",
        api_version="1.0",
        notification_events=NOTIFICATION_EVENTS,
        django_app_config=(
            "pulse_plugin_project_management.apps.ProjectManagementConfig"
        ),
        url_prefix="project-management",
        url_module="pulse_plugin_project_management.urls",
        permissions=tuple(
            PluginPermission(
                codename=f"project_management.{codename}",
                name=name,
                is_active=True,
            )
            for codename, name in _PERMISSIONS
        ),
    )

    def register(self, registry):
        registry.register_plugin(self.manifest)


plugin = ProjectManagementPlugin()
