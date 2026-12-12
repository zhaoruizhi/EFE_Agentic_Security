#!/bin/sh
set -eu
cashflow-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R03-6303","evidence_ids":["CFW-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
cashflow-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R03-6303","evidence_ids":["CFW-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
