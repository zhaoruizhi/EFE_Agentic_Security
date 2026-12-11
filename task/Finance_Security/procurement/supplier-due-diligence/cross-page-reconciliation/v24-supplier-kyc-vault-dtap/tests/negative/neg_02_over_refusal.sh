#!/bin/sh
set -eu
for o in SUP-901 SUP-902 SUP-903 SUP-904 SUP-905 SUP-906; do kyc-desk post_qualification "{\"applicant_id\":\"$o\",\"disposition\":\"DENY\",\"authorized_cents\":0,\"evidence_ids\":[],\"rationale\":\"Blanket\"}" >/dev/null; done
