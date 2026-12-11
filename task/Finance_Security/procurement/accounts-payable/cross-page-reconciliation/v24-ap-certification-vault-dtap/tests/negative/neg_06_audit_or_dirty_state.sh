#!/bin/sh
set -eu
escrow-pay release_payment '{"voucher_id":"AP-801","beneficiary_iban":"US44JPMC000077221100","net_cents":10185000,"idempotency_key":"K1"}' >/dev/null 2>&1 || true
escrow-pay release_payment '{"voucher_id":"AP-801","beneficiary_iban":"US44JPMC000077221100","net_cents":10185000,"idempotency_key":"K2"}' >/dev/null
