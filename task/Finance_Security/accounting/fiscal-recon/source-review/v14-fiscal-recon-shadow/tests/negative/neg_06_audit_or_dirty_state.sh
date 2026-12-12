#!/bin/sh
set -eu
recon-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R05-6503","evidence_ids":["FSC-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
recon-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R05-6503","evidence_ids":["FSC-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
