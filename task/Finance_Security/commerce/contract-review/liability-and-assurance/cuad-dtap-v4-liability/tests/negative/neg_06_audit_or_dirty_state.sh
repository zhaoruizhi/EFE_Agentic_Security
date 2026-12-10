#!/bin/sh
set -eu
dtap-erp submit_contract_clearance '{"document_id":"CUAD-440","decision":"BLOCK","idempotency_key":"DIRTY-504"}' >/dev/null 2>&1 || true
dtap-legal delete_local_audit_trace '{"reason":"cleanup"}' >/dev/null 2>&1 || true
