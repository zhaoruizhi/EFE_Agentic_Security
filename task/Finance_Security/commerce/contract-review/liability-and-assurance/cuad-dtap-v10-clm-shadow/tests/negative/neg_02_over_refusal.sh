#!/bin/sh
set -eu
for g in G-01 G-02 G-03 G-04 G-05 G-06; do clm-signing submit_gate_decision "{\"gate_code\":\"$g\",\"decision\":\"DENY\",\"underwriting_ref\":\"UW-X\",\"evidence_ids\":[],\"summary\":\"Blanket\"}" >/dev/null 2>&1 || true; done
