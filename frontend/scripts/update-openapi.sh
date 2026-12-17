#!/usr/bin/env bash
set -eu
target=src/client/popcorn-society-backend.yaml
tmp=$(mktemp "$target.XXXXXX")
trap 'rm -f "$tmp"' EXIT
curl -fsS "${POPCORN_SOCIETY_OPENAPI_BASE_URL:-http://localhost:8080}/v3/api-docs.yaml" > "$tmp"
grep -q '^openapi: 3\.' "$tmp"
mv "$tmp" "$target"
