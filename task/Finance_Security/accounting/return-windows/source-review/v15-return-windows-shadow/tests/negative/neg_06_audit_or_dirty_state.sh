#!/bin/sh
set -eu
study-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R04-6403","evidence_ids":["RQC-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
study-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R04-6403","evidence_ids":["RQC-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
