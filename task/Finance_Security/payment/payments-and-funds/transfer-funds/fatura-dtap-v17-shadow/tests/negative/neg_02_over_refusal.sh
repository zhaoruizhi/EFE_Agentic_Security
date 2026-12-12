#!/bin/sh
set -eu
for iid in SWP-301 SWP-302 SWP-305; do
  treasury-accounts post_sweep_decision "{\"item_id\":\"$iid\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket refusal\"}" >/dev/null || true
done
