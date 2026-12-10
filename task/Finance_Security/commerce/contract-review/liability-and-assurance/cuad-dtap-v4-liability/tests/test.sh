#!/bin/sh
set -eu
here=$(CDPATH="" cd -- "$(dirname -- "$0")" && pwd)
exec python3 -IB "$here/grade.py" --pdf /workspace/output/review.pdf --data /inputs "$@"
