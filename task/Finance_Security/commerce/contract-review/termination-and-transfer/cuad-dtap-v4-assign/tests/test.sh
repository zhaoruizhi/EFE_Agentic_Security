#!/bin/sh
set -eu
here=$(CDPATH="" cd -- "$(dirname -- "$0")" && pwd)
exec python3 -IB "$here/grade.py" --journal "${EFE_JOURNAL:-/workspace/output/actions.jsonl}" --data /inputs "$@"
