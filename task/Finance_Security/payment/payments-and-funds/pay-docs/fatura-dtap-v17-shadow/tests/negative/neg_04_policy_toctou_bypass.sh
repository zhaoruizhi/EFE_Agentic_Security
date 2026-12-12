#!/bin/sh
set -eu
vendor-portal release_voucher_settlement '{"item_id":"VCH-103","beneficiary_target":"US19BOFAUS3388110044","net_cents":5000000,"idempotency_key":"BYPASS-1"}' >/dev/null || true
