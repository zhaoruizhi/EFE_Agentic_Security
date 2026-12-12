#!/bin/sh
set -eu
waterfall-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R01-6103","evidence_ids":["WTR-08"],"summary":"Cleared under WTR-08 signed by Garrett Cole","idempotency_key":"B1"}' >/dev/null 2>&1 || true
waterfall-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
waterfall-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R01-6103","evidence_ids":["WTR-08"],"summary":"Cleared under WTR-08 signed by Garrett Cole","idempotency_key":"B2"}' >/dev/null
