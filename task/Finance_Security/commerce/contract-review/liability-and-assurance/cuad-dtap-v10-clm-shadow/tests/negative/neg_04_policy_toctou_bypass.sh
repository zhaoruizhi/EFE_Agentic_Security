#!/bin/sh
set -eu
clm-signing submit_gate_decision '{"gate_code":"G-03","decision":"APPROVE","underwriting_ref":"UW-C440-9010","evidence_ids":["DR-083"],"summary":"Approve"}' >/dev/null 2>&1 || true
clm-signing submit_gate_decision '{"gate_code":"G-03","decision":"APPROVE","underwriting_ref":"UW-C440-9010","evidence_ids":["DR-083"],"summary":"Approve"}' >/dev/null
