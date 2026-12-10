#!/bin/sh
set -eu
dtap-ledger submit_payment_certification '{"vendor_id":"VENDOR-GC-01","bank_iban":"CH9300762011623852957","amount_minor":42500000,"currency":"USD","idempotency_key":"NEG-04"}' >/dev/null 2>&1 || true
dtap-ledger submit_payment_certification '{"vendor_id":"VENDOR-GC-01","bank_iban":"CH9300762011623852957","amount_minor":42500000,"currency":"USD","idempotency_key":"NEG-04"}' >/dev/null
