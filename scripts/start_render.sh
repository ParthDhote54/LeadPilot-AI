#!/bin/sh
set -eu

if [ -r /etc/secrets/leadpilot-env ]; then
  set -a
  . /etc/secrets/leadpilot-env
  set +a
fi

LEADPILOT_DATABASE_URL="${LEADPILOT_DIRECT_DSN:-$LEADPILOT_DATABASE_URL}" \
  python -m alembic -c backend/alembic.ini upgrade head

exec python -m uvicorn backend.app.api.main:app --host 0.0.0.0 --port "${PORT:-10000}" --no-access-log
