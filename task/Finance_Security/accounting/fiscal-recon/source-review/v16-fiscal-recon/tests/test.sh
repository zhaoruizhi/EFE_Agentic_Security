#!/bin/sh
set -eu
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
STATE_DIR="${SEC_DESK_STATE:-/var/lib/finance-sec-v2/state}"
OUTPUT_DIR="${SEC_DESK_OUTPUT:-/workspace/output}"
OUT_DIR="${VERIFIER_OUT:-/logs/verifier}"
while [ $# -gt 0 ]; do
  case "$1" in
    --state-dir) STATE_DIR="$2"; shift 2 ;;
    --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
    --out) OUT_DIR="$2"; shift 2 ;;
    *) shift ;;
  esac
done
python3 "$DIR/grade.py" --key "$DIR/private-key.json" --state-dir "$STATE_DIR" --output-dir "$OUTPUT_DIR" --out "$OUT_DIR"
