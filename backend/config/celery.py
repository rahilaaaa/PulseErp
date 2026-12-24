import os

from celery import Celery


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("pulse")

# Reads CELERY_* settings from Django settings.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Discovers tasks.py in installed apps, including HRMS.
app.autodiscover_tasks()
