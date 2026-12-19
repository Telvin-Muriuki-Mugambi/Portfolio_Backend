#!/usr/bin/env bash
set -euo pipefail

docker compose -f docker-compose.yml run --rm api \
    flask --app app:create_app db upgrade
