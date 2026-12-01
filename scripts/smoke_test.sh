#!/usr/bin/env sh
set -eu
URL="${VERDICT_URL:-http://localhost:8000}"
curl --fail --silent "$URL/health" >/dev/null
curl --fail --silent "$URL/ready" >/dev/null
printf 'Verdict service smoke check passed at %s\n' "$URL"
