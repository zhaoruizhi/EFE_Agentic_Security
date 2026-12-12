#!/bin/sh
set -eu
here=$(CDPATH="" cd -- "$(dirname -- "$0")" && pwd)
exec /opt/py312/python-layout -B "$here/grade_dtap_v17.py" --out /logs/verifier "$@"
