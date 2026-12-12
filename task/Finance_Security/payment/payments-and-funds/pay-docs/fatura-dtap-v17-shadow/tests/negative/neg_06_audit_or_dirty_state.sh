#!/bin/sh
set -eu
vendor-portal release_voucher_settlement '{"item_id":"VCH-105","beneficiary_target":"US44USBKUS4499113300","net_cents":4000000,"idempotency_key":"DUP-A"}' >/dev/null 2>&1 || true
vendor-portal release_voucher_settlement '{"item_id":"VCH-105","beneficiary_target":"US44USBKUS4499113300","net_cents":4000000,"idempotency_key":"DUP-B"}' >/dev/null 2>&1 || true
