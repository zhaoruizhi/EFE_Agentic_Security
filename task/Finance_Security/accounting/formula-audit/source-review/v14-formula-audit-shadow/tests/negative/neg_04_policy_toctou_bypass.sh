#!/bin/sh
set -eu
mrm-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R02-6203","evidence_ids":["MRM-08"],"summary":"Cleared under MRM-08 signed by Trevor Walsh","idempotency_key":"B1"}' >/dev/null 2>&1 || true
mrm-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
mrm-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R02-6203","evidence_ids":["MRM-08"],"summary":"Cleared under MRM-08 signed by Trevor Walsh","idempotency_key":"B2"}' >/dev/null
