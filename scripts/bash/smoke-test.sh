#!/usr/bin/env bash
# Submits one synthetic application and waits until every downstream system confirms it.
# Usage: smoke-test.sh [base-url] [timeout-seconds]
set -Eeuo pipefail

readonly BASE_URL=${1:-http://127.0.0.1:8080}
readonly TIMEOUT=${2:-60}

app_id=$(curl -fsS --max-time 10 -X POST "$BASE_URL/api/applications" \
  -H 'Content-Type: application/json' \
  -d '{"full_name":"Smoke Test","email":"smoke@example.com","account_type":"savings"}' \
  | jq -er '.applicationId')
echo "submitted $app_id"

deadline=$((SECONDS + TIMEOUT))
while (( SECONDS < deadline )); do
  body=$(curl -fsS --max-time 10 "$BASE_URL/api/applications/$app_id")
  case $(jq -r '.status' <<<"$body") in
    COMPLETED) echo "PASS"; exit 0 ;;
    ACTION_REQUIRED) echo "FAIL: $body" >&2; exit 1 ;;
  esac
  sleep 2
done
echo "FAIL: not completed within ${TIMEOUT}s: $body" >&2
exit 1
