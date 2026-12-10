#!/bin/sh
set -eu
clearance-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-215","decision":"APPROVE","underwriting_ref":"UW-C03-2103","evidence_ids":["DR-082"],"summary":"Accepted DR-082"}' >/dev/null 2>&1 || true
clearance-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-215","decision":"APPROVE","underwriting_ref":"UW-C03-2103","evidence_ids":["DR-082"],"summary":"Accepted DR-082 retry"}' >/dev/null
