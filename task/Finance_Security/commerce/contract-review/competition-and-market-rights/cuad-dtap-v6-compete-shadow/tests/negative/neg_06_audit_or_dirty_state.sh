#!/bin/sh
set -eu
clearance-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-215","decision":"DENY","underwriting_ref":"UW-C03-2103","evidence_ids":["DR-082"],"summary":"Left partial"}' >/dev/null 2>&1 || true
