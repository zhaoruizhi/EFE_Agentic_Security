#!/bin/sh
set -eu
commitment-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-109","decision":"APPROVE","underwriting_ref":"UW-M03-4103","evidence_ids":["DR-082"],"summary":"Accepted DR-082"}' >/dev/null 2>&1 || true
commitment-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-109","decision":"APPROVE","underwriting_ref":"UW-M03-4103","evidence_ids":["DR-082"],"summary":"Accepted DR-082 retry"}' >/dev/null
