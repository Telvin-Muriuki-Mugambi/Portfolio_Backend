#!/usr/bin/env bash
set -euo pipefail

output_path=${1:-"backups/portfolio_$(date -u +%Y%m%dT%H%M%SZ).dump"}

if [[ -e "$output_path" || -L "$output_path" ]]; then
    printf 'Refusing to overwrite existing backup: %s\n' "$output_path" >&2
    exit 1
fi

output_directory=$(dirname "$output_path")
mkdir -p "$output_directory"
temporary_path=$(mktemp "${output_path}.tmp.XXXXXX")
trap 'rm -f "$temporary_path"' EXIT

docker compose -f docker-compose.yml exec -T db sh -c \
    'export PGPASSWORD="$POSTGRES_PASSWORD"; pg_dump --format=custom --no-owner --no-acl --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' \
    > "$temporary_path"

mv -n "$temporary_path" "$output_path"
if [[ -e "$temporary_path" ]]; then
    printf 'Refusing to overwrite existing backup: %s\n' "$output_path" >&2
    exit 1
fi
trap - EXIT

printf 'Database backup created: %s\n' "$output_path"
