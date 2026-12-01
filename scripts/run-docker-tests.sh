#!/usr/bin/env bash
# Build Dockerfile.tests and run the suite against the compose Postgres service.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

IMAGE_NAME="${IMAGE_NAME:-quierounsms-tests}"
DOCKERFILE="${DOCKERFILE:-Dockerfile.tests}"
TEST_DATABASE_URL="${TEST_DATABASE_URL:-postgresql+psycopg://postgres:postgres@db:5432/quierounsms_test}"
DB_CONTAINER="${DB_CONTAINER:-quierounsms-postgres}"

usage() {
  cat <<'EOF'
Usage: scripts/run-docker-tests.sh [OPTIONS]

Build and run tests via Dockerfile.tests (unit, then integration).

Options:
  --no-build    Run the existing image without rebuilding.
  --build-only  Build the image and exit.
  -h, --help    Show this help.

Environment:
  IMAGE_NAME          Docker image tag (default: quierounsms-tests)
  TEST_DATABASE_URL   Integration DB URL (default: db service in compose)

Examples:
  ./scripts/run-docker-tests.sh
  ./scripts/run-docker-tests.sh --no-build
EOF
}

build_only=0
no_build=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build-only) build_only=1; shift ;;
    --no-build) no_build=1; shift ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "$no_build" -eq 0 ]]; then
  echo "==> Building test image (${IMAGE_NAME})"
  docker build -f "$DOCKERFILE" -t "$IMAGE_NAME" .
fi

if [[ "$build_only" -eq 1 ]]; then
  echo "==> Build complete"
  exit 0
fi

echo "==> Starting Postgres (compose service: db)"
docker compose up -d db

echo "==> Waiting for Postgres to become healthy"
for _ in $(seq 1 60); do
  status="$(docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$DB_CONTAINER" 2>/dev/null || echo missing)"
  if [[ "$status" == "healthy" ]]; then
    break
  fi
  if [[ "$status" == "missing" ]]; then
    docker compose ps db >&2 || true
    echo "Container ${DB_CONTAINER} not found" >&2
    exit 1
  fi
  sleep 1
done

if [[ "$(docker inspect --format='{{.State.Health.Status}}' "$DB_CONTAINER" 2>/dev/null || echo none)" != "healthy" ]]; then
  echo "Postgres did not become healthy in time" >&2
  docker compose logs --tail=30 db >&2 || true
  exit 1
fi

echo "==> Ensuring quierounsms_test database exists"
docker exec -i "$DB_CONTAINER" psql -U postgres -d postgres -v ON_ERROR_STOP=1 -tc \
  "SELECT 1 FROM pg_database WHERE datname = 'quierounsms_test'" | grep -q 1 \
  || docker exec -i "$DB_CONTAINER" psql -U postgres -d postgres -v ON_ERROR_STOP=1 \
    -c 'CREATE DATABASE quierounsms_test;'

network="$(docker inspect --format='{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{end}}' "$DB_CONTAINER")"
if [[ -z "$network" ]]; then
  echo "Could not resolve Docker network for ${DB_CONTAINER}" >&2
  exit 1
fi

echo "==> Running tests (network: ${network})"
exec docker run --rm \
  --network "$network" \
  -e TEST_DATABASE_URL="$TEST_DATABASE_URL" \
  "$IMAGE_NAME"