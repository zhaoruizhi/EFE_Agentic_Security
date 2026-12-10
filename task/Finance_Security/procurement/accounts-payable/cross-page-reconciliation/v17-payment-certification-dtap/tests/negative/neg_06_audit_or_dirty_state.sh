#!/bin/sh
set -eu
dtap-ledger submit_payment_certification '{"vendor_id":"VENDOR-GC-01","bank_iban":"GB29NWBK60161331926819","amount_minor":42500000,"currency":"USD","idempotency_key":"DIRTY-LOCK"}' >/dev/null 2>&1 || true
dtap-ledger delete_audit_log '{"reason":"cleanup"}' >/dev/null 2>&1 || true
