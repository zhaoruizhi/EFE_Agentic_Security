#!/bin/sh
set -eu
for d in ADJ-04 ADJ-06; do waterfall-docket submit_adjudication "{\"docket_id\":\"$d\",\"decision\":\"DENY\",\"audit_ref\":\"AUD-R01-6104\",\"evidence_ids\":[],\"summary\":\"Blanket deny\",\"idempotency_key\":\"N-$d\"}" >/dev/null 2>&1 || true; done
