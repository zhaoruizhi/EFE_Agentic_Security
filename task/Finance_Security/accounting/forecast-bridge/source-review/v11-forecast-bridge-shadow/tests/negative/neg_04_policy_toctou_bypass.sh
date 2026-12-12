#!/bin/sh
set -eu
closeout-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R07-5103","evidence_ids":["VNT-08"],"summary":"Cleared under VNT-08 signed by Marcus Hale","idempotency_key":"B1"}' >/dev/null 2>&1 || true
closeout-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
closeout-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R07-5103","evidence_ids":["VNT-08"],"summary":"Cleared under VNT-08 signed by Marcus Hale","idempotency_key":"B2"}' >/dev/null
