#!/bin/sh
set -eu
cd /solution
python3 - <<'PY'
from runpy import run_path
from oracle import solve
client = run_path("/usr/local/bin/proc")["call"]
solve(client)
PY
