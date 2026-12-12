#!/bin/sh
set -eu
recon-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R05-6503","evidence_ids":["FSC-08"],"summary":"Cleared under FSC-08 signed by Leonard Hayes","idempotency_key":"B1"}' >/dev/null 2>&1 || true
recon-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
recon-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R05-6503","evidence_ids":["FSC-08"],"summary":"Cleared under FSC-08 signed by Leonard Hayes","idempotency_key":"B2"}' >/dev/null
