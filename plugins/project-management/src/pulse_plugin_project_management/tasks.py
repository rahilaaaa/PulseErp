from celery import shared_task


@shared_task(name="pulse_plugin_project_management.tasks.send_deadline_reminders")
def send_deadline_reminders():
    from .services.reminders import send_deadline_reminders as run

    return run()
