"""Create the disposable QA database. Prints only the database name.

Usage (from the repo root):  PULSE_QA_DATABASE_NAME=pulse_qa_hrms_phase3c python scripts/qa/hrms-phase3c/create_qa_db.py
"""
import psycopg

from qa_guard import connection_values, qa_database_name_from_env

name = qa_database_name_from_env()
creds = connection_values()
conn = psycopg.connect(dbname="postgres", autocommit=True, **creds)
with conn.cursor() as cur:
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
    if cur.fetchone():
        print("exists:", name)
    else:
        cur.execute(f'CREATE DATABASE "{name}"')
        print("created:", name)
conn.close()
