#!/bin/sh
# Apply database migrations, then start whatever command the container was given.
set -e
alembic upgrade head
exec "$@"
