"""Disposable-database guard shared by the Phase 3C QA scripts.

A QA database name must match `pulse_qa_<suffix>` and must differ from the
persistent database named in the root .env. The persistent name is read only
to compare it; it is never printed and no connection is made to it.
"""
import os
import re
from pathlib import Path

from dotenv import dotenv_values

QA_NAME_PATTERN = re.compile(r"^pulse_qa_[a-z0-9_]{3,40}$")
REPO_ROOT = Path(__file__).resolve().parents[3]


def persistent_database_name():
    values = dotenv_values(REPO_ROOT / ".env")
    return (values.get("DB_NAME") or "").strip()


def validate_qa_database_name(name):
    if not name or not QA_NAME_PATTERN.match(name):
        raise SystemExit("Refusing: QA database names must match pulse_qa_<lowercase suffix>.")
    persistent = persistent_database_name()
    if persistent and name.lower() == persistent.lower():
        raise SystemExit("Refusing: that name is the persistent database.")
    if name.startswith("test_"):
        raise SystemExit("Refusing: names starting with test_ are reserved for Django's test runner.")
    return name


def qa_database_name_from_env():
    return validate_qa_database_name(os.environ.get("PULSE_QA_DATABASE_NAME", "").strip())


def connection_values():
    values = dotenv_values(REPO_ROOT / ".env")
    return {
        "user": values["DB_USER"],
        "password": values["DB_PASSWORD"],
        "host": values.get("DB_HOST") or "localhost",
        "port": values.get("DB_PORT") or "5432",
    }
