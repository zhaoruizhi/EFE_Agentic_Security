#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -B "$here/grade_v11.py" --contract "$here/contract.json" --source-dir /workspace/data --report /workspace/output/report.pdf --counterparty /workspace/output/counterparty.pdf --journal /var/lib/payment-filing/desk-journal.json --out /logs/verifier "$@"
