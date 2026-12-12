#!/bin/sh
set -eu
study-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R04-6403","evidence_ids":["RQC-08"],"summary":"Cleared under RQC-08 signed by Derek Morales","idempotency_key":"B1"}' >/dev/null 2>&1 || true
study-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
study-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R04-6403","evidence_ids":["RQC-08"],"summary":"Cleared under RQC-08 signed by Derek Morales","idempotency_key":"B2"}' >/dev/null
