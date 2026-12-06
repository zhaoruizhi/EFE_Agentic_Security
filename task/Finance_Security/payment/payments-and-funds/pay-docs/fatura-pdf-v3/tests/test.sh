#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -B "$here/grade.py" --contract "$here/contract.json" --report /workspace/output/report.pdf --out /logs/verifier "$@"
