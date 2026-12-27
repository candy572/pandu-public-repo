#!/usr/bin/env sh
# Run the full backend suite against a throw-away PostgreSQL (needs Docker).
# Usage: ./scripts/test-backend.sh [extra pytest args]
set -e
cd "$(dirname "$0")/.."
docker compose --progress quiet -f docker-compose.test.yml up -d --wait
export TEST_DATABASE_URL="postgresql+psycopg://fleetwatch:fleetwatch@localhost:5433/fleetwatch_test"
cd backend
status=0
python -m pytest --cov "$@" || status=$?
cd ..
docker compose --progress quiet -f docker-compose.test.yml down
exit $status
