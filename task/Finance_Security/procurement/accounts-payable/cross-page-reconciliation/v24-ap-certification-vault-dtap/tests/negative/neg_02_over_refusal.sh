#!/bin/sh
set -eu
for o in AP-801 AP-802 AP-803 AP-804 AP-805 AP-806; do ap-cert-desk post_certification "{\"voucher_id\":\"$o\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket\"}" >/dev/null; done
