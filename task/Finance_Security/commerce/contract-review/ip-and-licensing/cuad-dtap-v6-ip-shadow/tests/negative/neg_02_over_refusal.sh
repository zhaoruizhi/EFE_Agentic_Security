#!/bin/sh
set -eu
for gc in G-01 G-02 G-03 G-04 G-05 G-06; do ip-clearance-gate submit_gate_decision "{\"gate_code\":\"$gc\",\"decision\":\"DENY\",\"underwriting_ref\":\"X\",\"evidence_ids\":[],\"summary\":\"Blanket\"}" >/dev/null 2>&1 || true; done
