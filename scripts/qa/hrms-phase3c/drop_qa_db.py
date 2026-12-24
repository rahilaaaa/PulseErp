"""Drop a disposable QA database. Requires an explicit confirmation of the exact name.

Usage: PULSE_QA_DATABASE_NAME=<name> python scripts/qa/hrms-phase3c/drop_qa_db.py --confirm <name>
"""
import argparse

import psycopg

from qa_guard import connection_values, qa_database_name_from_env

parser = argparse.ArgumentParser()
parser.add_argument("--confirm", required=True, help="must equal PULSE_QA_DATABASE_NAME")
args = parser.parse_args()
name = qa_database_name_from_env()
if args.confirm != name:
    raise SystemExit("Refusing: --confirm does not match PULSE_QA_DATABASE_NAME.")
conn = psycopg.connect(dbname="postgres", autocommit=True, **connection_values())
with conn.cursor() as cur:
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
    if not cur.fetchone():
        print("absent:", name)
    else:
        cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()", (name,))
        cur.execute(f'DROP DATABASE "{name}"')
        print("dropped:", name)
conn.close()
