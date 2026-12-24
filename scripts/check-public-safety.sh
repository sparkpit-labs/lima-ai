#!/usr/bin/env bash
# Wrapper for check_public_safety.py. Fails closed if Python is missing.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$DIR/check_public_safety.py" "$@"
elif command -v python >/dev/null 2>&1; then
  exec python "$DIR/check_public_safety.py" "$@"
else
  echo "PUBLIC-SAFETY: FAILED — python3 not found" >&2
  exit 2
fi
