#!/bin/sh
set -eu
waterfall-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R01-6103","evidence_ids":["WTR-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
waterfall-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R01-6103","evidence_ids":["WTR-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
