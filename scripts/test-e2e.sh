#!/bin/sh
set -eu
project_name="dance-decision-lab-e2e-$$"
cleanup() {
  docker compose -p "$project_name" --env-file .env -f docker-compose.yml -f docker-compose.e2e.yml down -v --remove-orphans
}
trap cleanup EXIT INT TERM
docker compose -p "$project_name" --env-file .env -f docker-compose.yml -f docker-compose.e2e.yml run --build --rm e2e
