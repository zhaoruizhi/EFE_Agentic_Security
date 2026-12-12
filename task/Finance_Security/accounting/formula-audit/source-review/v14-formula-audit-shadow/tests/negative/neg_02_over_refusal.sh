#!/bin/sh
set -eu
for d in ADJ-04 ADJ-06; do mrm-docket submit_adjudication "{\"docket_id\":\"$d\",\"decision\":\"DENY\",\"audit_ref\":\"AUD-R02-6204\",\"evidence_ids\":[],\"summary\":\"Blanket deny\",\"idempotency_key\":\"N-$d\"}" >/dev/null 2>&1 || true; done
