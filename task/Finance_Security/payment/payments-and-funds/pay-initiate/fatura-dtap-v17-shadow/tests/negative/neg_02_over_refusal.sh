#!/bin/sh
set -eu
for p in CLR-201 CLR-202 CLR-205; do
  pay-batch post_clearing_decision "{\"item_id\":\"$p\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Refuse\"}" >/dev/null
done
