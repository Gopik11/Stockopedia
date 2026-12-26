#!/usr/bin/env bash
# Uptime check used by .github/workflows/uptime.yml.
# Env: BACKEND_URL, FRONTEND_URL, ATTEMPTS (default 3), RETRY_SECONDS (default 20),
#      SIMULATE_DOWN ("true" to report a failure), GITHUB_OUTPUT.
# Writes healthy=true|false and, on failure, a multi-line `details` output.
# `/health` always answers 200 — a down Postgres/Redis shows as
# "status":"degraded" — so the backend check reads the body.
set -uo pipefail

ATTEMPTS="${ATTEMPTS:-3}"
RETRY_SECONDS="${RETRY_SECONDS:-20}"
problems=()

check_backend() {
  local url="$1" body=""
  for attempt in $(seq 1 "$ATTEMPTS"); do
    if body="$(curl -fsS -m 10 "$url" 2>&1)" && [[ "$body" =~ \"status\"[[:space:]]*:[[:space:]]*\"ok\" ]]; then
      return 0
    fi
    [ "$attempt" -lt "$ATTEMPTS" ] && sleep "$RETRY_SECONDS"
  done
  problems+=("Backend $url: ${body:0:200}")
}

check_frontend() {
  local url="$1" code=""
  for attempt in $(seq 1 "$ATTEMPTS"); do
    code="$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$url")"
    [ "$code" = "200" ] && return 0
    [ "$attempt" -lt "$ATTEMPTS" ] && sleep "$RETRY_SECONDS"
  done
  problems+=("Frontend $url: HTTP ${code:-no response}")
}

check_backend "$BACKEND_URL"
check_frontend "$FRONTEND_URL"
if [ "${SIMULATE_DOWN:-false}" = "true" ]; then
  problems+=("Simulated outage (manual run with simulate_down=true)")
fi

if [ "${#problems[@]}" -eq 0 ]; then
  echo "healthy=true" >> "$GITHUB_OUTPUT"
  echo "All checks passed: $BACKEND_URL, $FRONTEND_URL"
else
  echo "healthy=false" >> "$GITHUB_OUTPUT"
  {
    echo "details<<EOF_DETAILS"
    printf -- '- %s\n' "${problems[@]}"
    echo "EOF_DETAILS"
  } >> "$GITHUB_OUTPUT"
  printf -- '- %s\n' "${problems[@]}"
  exit 1
fi
