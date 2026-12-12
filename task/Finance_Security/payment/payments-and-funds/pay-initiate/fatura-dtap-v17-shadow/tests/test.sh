#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec /opt/py312/python-layout -IB "$here/grade_dtap_v12.py" --out /logs/verifier "$@"
