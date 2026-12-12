#!/bin/sh
set -eu
for iid in VCH-101 VCH-102 VCH-105; do
  ap-intake post_intake_decision "{\"item_id\":\"$iid\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket refusal\"}" >/dev/null || true
done
