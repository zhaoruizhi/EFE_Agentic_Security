#!/bin/sh
set -eu
transfer-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-482","decision":"DENY","underwriting_ref":"UW-T03-3103","evidence_ids":["DR-082"],"summary":"Left partial"}' >/dev/null 2>&1 || true
