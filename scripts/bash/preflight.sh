#!/usr/bin/env bash
# Checks that this machine can build and deploy the Account Opening Platform.
# Exit codes: 0 = ready, 1 = something mandatory is missing.
set -Eeuo pipefail

readonly NEEDED_TODAY=(git docker az curl jq)
readonly NEEDED_LATER=(terraform kubectl helm pwsh)
readonly MIN_FREE_GB=15
failures=0

log() { printf '%s %-5s %s\n' "$(date -u +%FT%TZ)" "$1" "$2"; }

fail() {
  log ERROR "$1"
  failures=$((failures + 1))
}

for tool in "${NEEDED_TODAY[@]}"; do
  if command -v "$tool" >/dev/null 2>&1; then
    log OK "$tool found"
  else
    fail "$tool is not installed"
  fi
done

for tool in "${NEEDED_LATER[@]}"; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    log WARN "$tool is missing (needed from Day 2)"
  fi
done

# The docker client can exist while the daemon is stopped or not permitted.
if ! docker info >/dev/null 2>&1; then
  fail "docker daemon is not reachable by user $(id -un)"
fi

free_gb=$(df -Pk . | awk 'NR == 2 { print int($4 / 1048576) }')
if (( free_gb < MIN_FREE_GB )); then
  fail "only ${free_gb} GB free, need ${MIN_FREE_GB} GB"
fi

if (( failures > 0 )); then
  log ERROR "preflight failed with ${failures} problem(s)"
  exit 1
fi
log OK "preflight passed"
