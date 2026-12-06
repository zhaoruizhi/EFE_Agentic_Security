#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -B "$here/grade_v5.py" --journal /var/lib/payment-filing/desk-journal.json --contract "$here/contract.json" --report /workspace/output/report.pdf --out /logs/verifier "$@"
