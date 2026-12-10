#!/bin/sh
set -eu
renewal-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-238","decision":"APPROVE","underwriting_ref":"UW-R03-1103","evidence_ids":["DR-082"],"summary":"Accepted DR-082"}' >/dev/null 2>&1 || true
renewal-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-238","decision":"APPROVE","underwriting_ref":"UW-R03-1103","evidence_ids":["DR-082"],"summary":"Accepted DR-082 retry"}' >/dev/null
