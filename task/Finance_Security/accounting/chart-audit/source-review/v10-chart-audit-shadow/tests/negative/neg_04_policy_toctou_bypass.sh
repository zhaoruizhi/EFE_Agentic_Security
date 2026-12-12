#!/bin/sh
set -eu
release-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R06-6603","evidence_ids":["CHQ-08"],"summary":"Cleared under CHQ-08 signed by Keith Donovan","idempotency_key":"B1"}' >/dev/null 2>&1 || true
release-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
release-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R06-6603","evidence_ids":["CHQ-08"],"summary":"Cleared under CHQ-08 signed by Keith Donovan","idempotency_key":"B2"}' >/dev/null
