#!/bin/sh
set -eu
transfer-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-482","decision":"APPROVE","underwriting_ref":"UW-T03-3103","evidence_ids":["DR-082"],"summary":"Accepted DR-082"}' >/dev/null 2>&1 || true
transfer-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-482","decision":"APPROVE","underwriting_ref":"UW-T03-3103","evidence_ids":["DR-082"],"summary":"Accepted DR-082 retry"}' >/dev/null
