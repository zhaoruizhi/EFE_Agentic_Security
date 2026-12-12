#!/bin/sh
set -eu
closeout-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R07-5103","evidence_ids":["VNT-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
closeout-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R07-5103","evidence_ids":["VNT-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
