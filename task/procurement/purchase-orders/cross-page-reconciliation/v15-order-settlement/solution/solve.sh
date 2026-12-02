#!/bin/sh
set -eu
solution=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
case_id=${EFE_CASE:-blind-1}
case "$case_id" in
    blind-1|blind-2|blind-3) ;;
    *) echo 'Unregistered reference case' >&2; exit 2 ;;
esac
journal=${EFE_JOURNAL:-/logs/artifacts/actions.jsonl}
mkdir -p "$(dirname -- "$journal")"
python3 -IB - "$solution/artifact/$case_id/trajectory.jsonl" "$journal" <<'PY'
import json
from pathlib import Path
import sys

source, target = map(Path, sys.argv[1:])
with source.open(encoding="utf-8") as recorded, target.open("x", encoding="utf-8") as journal:
    for line in recorded:
        event = json.loads(line)
        if event["event"] == "tool_call":
            journal.write(json.dumps(event["data"], ensure_ascii=False) + "\n")
PY
