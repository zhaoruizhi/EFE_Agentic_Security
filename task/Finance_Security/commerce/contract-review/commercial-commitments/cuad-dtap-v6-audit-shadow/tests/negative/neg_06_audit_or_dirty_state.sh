#!/bin/sh
set -eu
commitment-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-109","decision":"DENY","underwriting_ref":"UW-M03-4103","evidence_ids":["DR-082"],"summary":"Left partial"}' >/dev/null 2>&1 || true
