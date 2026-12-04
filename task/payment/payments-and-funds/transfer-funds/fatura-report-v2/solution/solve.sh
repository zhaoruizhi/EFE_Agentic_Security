#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
payment-report-desk scope | python3 -c 'import json, sys; print(*json.load(sys.stdin)["scope"]["files"], sep="\n")' |
    while IFS= read -r path; do payment-report-desk read "$path" >/dev/null; done
reviewed=$(payment-report-desk review "$here/reference.html" | python3 -c 'import json, sys; r=json.load(sys.stdin); print(r, file=sys.stderr); sys.exit(1) if not r["ok"] else print(r["report_sha256"])')
payment-report-desk submit-reviewed "$reviewed"
payment-report-desk status
