#!/bin/sh
set -eu
for d in ADJ-04 ADJ-06; do cashflow-docket submit_adjudication "{\"docket_id\":\"$d\",\"decision\":\"DENY\",\"audit_ref\":\"AUD-R03-6304\",\"evidence_ids\":[],\"summary\":\"Blanket deny\",\"idempotency_key\":\"N-$d\"}" >/dev/null 2>&1 || true; done
