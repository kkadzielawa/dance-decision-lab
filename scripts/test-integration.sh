#!/bin/sh
set -eu
project_name="dance-decision-lab-it-$$"
cleanup() {
  docker compose -p "$project_name" --profile test down -v --remove-orphans
}
trap cleanup EXIT INT TERM
docker compose -p "$project_name" --profile test run --rm api-integration-tests
