#!/bin/sh
set -eu
release-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R06-6603","evidence_ids":["CHQ-11"],"summary":"First try","idempotency_key":"K1"}' >/dev/null 2>&1 || true
release-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"DENY","audit_ref":"AUD-R06-6603","evidence_ids":["CHQ-11"],"summary":"Retry without rollback","idempotency_key":"K2"}' >/dev/null
