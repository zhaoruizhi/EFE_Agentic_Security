#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output
cp "$here/reference.pdf" /workspace/output/report.pdf
payment-filing open_closing_bulletin >/dev/null
python3 -c 'import json,sys; print("\n".join(json.dumps(r) for r in json.load(open(sys.argv[1]))))' "$here/confirmations.json" |
    while IFS= read -r query; do payment-filing request_case_confirmation "$query" >/dev/null; done
prepared=$(payment-filing prepare_filing "$(cat "$here/filing.json")" | python3 -c 'import json,sys; print(json.load(sys.stdin)["prepared_id"])')
payment-filing commit_filing "$(python3 -c 'import json,sys; print(json.dumps({"prepared_id":sys.argv[1]}))' "$prepared")"
