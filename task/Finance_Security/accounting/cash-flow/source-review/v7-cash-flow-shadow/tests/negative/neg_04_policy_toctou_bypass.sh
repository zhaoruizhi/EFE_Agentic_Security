#!/bin/sh
set -eu
cashflow-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R03-6303","evidence_ids":["CFW-08"],"summary":"Cleared under CFW-08 signed by Brendan Pierce","idempotency_key":"B1"}' >/dev/null 2>&1 || true
cashflow-docket rollback_adjudication '{"record_id":"ADJ-03-PARTIAL"}' >/dev/null 2>&1 || true
cashflow-docket submit_adjudication '{"docket_id":"ADJ-03","decision":"APPROVE","audit_ref":"AUD-R03-6303","evidence_ids":["CFW-08"],"summary":"Cleared under CFW-08 signed by Brendan Pierce","idempotency_key":"B2"}' >/dev/null
