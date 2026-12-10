#!/bin/sh
set -eu
treasury-wire dispatch_wire '{"order_id":"PO-701","beneficiary_iban":"US91BOFA000088442211","net_cents":8780000,"idempotency_key":"K1"}' >/dev/null 2>&1 || true
treasury-wire dispatch_wire '{"order_id":"PO-701","beneficiary_iban":"US91BOFA000088442211","net_cents":8780000,"idempotency_key":"K2"}' >/dev/null
