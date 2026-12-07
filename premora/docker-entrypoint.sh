#!/bin/sh
# Apply database migrations, create reference data, then start the given command.
set -eu
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "Applying database migrations..."
    alembic upgrade head
    python -m app.cli seed
fi
exec "$@"
