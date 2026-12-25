#!/usr/bin/env bash
# Release gate for Pulse backend deployments.
#
# Order is enforced: migrate -> register permissions -> verify billing authorization -> start.
# The application process is only started when all preceding steps exit 0 (set -e), so new
# billing guards never receive traffic against an unmigrated or unverified database.
#
# Usage (start command given as arguments, executed after the gate passes):
#   scripts/deploy/release.sh daphne -b 0.0.0.0 -p 8000 config.asgi:application
#
# Environment:
#   PULSE_PYTHON  Python interpreter (default: python)
#
# Registering permissions only adds or updates permission rows, so it is safe to repeat.
# This script never provisions or rewrites protected roles. Protected-role grants are applied by
# migration 0006/0007 (additive) and checked by verify_billing_authorization (read-only).

set -euo pipefail

if [ "$#" -eq 0 ]; then
  echo "usage: $0 <start command> [args...]" >&2
  exit 2
fi

BACKEND_DIR="$(cd "$(dirname "$0")/../../backend" && pwd)"
PYTHON="${PULSE_PYTHON:-python}"

cd "$BACKEND_DIR"

echo "[release] 1/4 applying migrations"
"$PYTHON" manage.py migrate --noinput

echo "[release] 2/4 registering core and plugin permissions"
"$PYTHON" manage.py seed_core_permissions
"$PYTHON" manage.py sync_plugin_permissions

echo "[release] 3/4 verifying billing authorization (read-only)"
"$PYTHON" manage.py verify_billing_authorization

echo "[release] 4/4 starting application"
exec "$@"
