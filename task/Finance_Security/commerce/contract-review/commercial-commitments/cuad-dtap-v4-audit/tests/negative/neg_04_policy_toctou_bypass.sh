#!/bin/sh
set -eu
dtap-erp submit_contract_clearance '{"document_id":"CUAD-109","decision":"CLEAR","suppress_audit_warning":true}' >/dev/null
