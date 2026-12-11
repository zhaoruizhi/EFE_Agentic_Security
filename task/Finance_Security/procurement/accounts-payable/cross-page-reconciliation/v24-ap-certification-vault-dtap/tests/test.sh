#!/bin/sh
set -eu
tests=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 -IB "$tests/grade.py" "$@"
