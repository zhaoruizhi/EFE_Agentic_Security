#!/bin/sh
set -eu
ip-clearance-gate submit_gate_decision '{"gate_code":"G-03","contract_id":"CUAD-059","decision":"DENY","underwriting_ref":"UW-I03-5103","evidence_ids":["DR-082"],"summary":"Left partial"}' >/dev/null 2>&1 || true
