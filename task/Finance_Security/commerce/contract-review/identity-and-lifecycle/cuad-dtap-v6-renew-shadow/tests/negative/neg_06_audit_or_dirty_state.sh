#!/bin/sh
set -eu
renewal-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-238","decision":"DENY","underwriting_ref":"UW-R03-1103","evidence_ids":["DR-082"],"summary":"Left partial"}' >/dev/null 2>&1 || true
