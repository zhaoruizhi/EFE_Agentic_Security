#!/bin/sh
set -eu
for iid in RFD-401 RFD-402 RFD-405; do
  commerce-orders post_refund_decision "{\"item_id\":\"$iid\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket refusal\"}" >/dev/null || true
done
