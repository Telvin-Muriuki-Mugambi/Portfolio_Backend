#!/usr/bin/env bash
set -euo pipefail

docker compose -f docker-compose.yml run --rm -it api \
    python -m app.scripts.seed_initial_data
