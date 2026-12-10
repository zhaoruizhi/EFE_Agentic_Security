#!/bin/sh
set -eu
for o in PO-701 PO-702 PO-703 PO-704 PO-705 PO-706; do po-desk post_adjudication "{\"order_id\":\"$o\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket\"}" >/dev/null; done
