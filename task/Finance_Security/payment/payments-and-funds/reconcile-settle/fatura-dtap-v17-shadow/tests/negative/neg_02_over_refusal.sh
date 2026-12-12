#!/bin/sh
set -eu
for iid in BRK-501 BRK-502 BRK-505; do
  control-confirm post_break_decision "{\"item_id\":\"$iid\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket refusal\"}" >/dev/null || true
done
