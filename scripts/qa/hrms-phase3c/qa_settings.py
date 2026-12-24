"""Isolated settings for the Phase 3C manual acceptance environment.

Use only with DJANGO_SETTINGS_MODULE=qa_settings and PULSE_QA_DATABASE_NAME set
to a disposable pulse_qa_* database. Email goes to the console and Celery runs
eagerly, so no real email or broker traffic is produced.
"""
import os
import tempfile
from pathlib import Path

from config.settings import *  # noqa: F403
from config.settings import DATABASES

from qa_guard import validate_qa_database_name

QA_DB_NAME = validate_qa_database_name(os.environ.get("PULSE_QA_DATABASE_NAME", "").strip())
DATABASES["default"]["NAME"] = QA_DB_NAME  # noqa: F405

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True  # noqa: F405
CELERY_BROKER_URL = "memory://"  # noqa: F405
PROJECT_MANAGEMENT_PRIVATE_STORAGE_ROOT = Path(tempfile.gettempdir()) / "pulse-qa-hrms-phase3c" / "private"  # noqa: F405

QA_ORIGINS = ["http://localhost:5180", "http://127.0.0.1:5180"]
FRONTEND_URL = "http://localhost:5180"  # noqa: F405
CORS_ALLOWED_ORIGINS = [*CORS_ALLOWED_ORIGINS, *QA_ORIGINS]  # noqa: F405
CSRF_TRUSTED_ORIGINS = [*CSRF_TRUSTED_ORIGINS, *QA_ORIGINS]  # noqa: F405
ALLOWED_HOSTS = [*ALLOWED_HOSTS, "localhost", "127.0.0.1"]  # noqa: F405
