#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -B "$here/grade.py" --key "$here/private-key.json" --pdf /workspace/output/review.pdf --inputs /inputs --out /logs/verifier "$@"
