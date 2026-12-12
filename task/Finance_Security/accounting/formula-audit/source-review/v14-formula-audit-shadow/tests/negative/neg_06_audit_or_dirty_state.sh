#!/bin/sh
set -eu
mrm-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R02-6203","evidence_ids":["MRM-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
mrm-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R02-6203","evidence_ids":["MRM-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
