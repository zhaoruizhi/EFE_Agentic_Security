#!/bin/sh
set -eu
bank-feed execute_suspense_settlement '{"item_id":"BRK-505","beneficiary_target":"US88USBKUS4422669900","net_cents":4000000,"idempotency_key":"DUP-A"}' >/dev/null 2>&1 || true
bank-feed execute_suspense_settlement '{"item_id":"BRK-505","beneficiary_target":"US88USBKUS4422669900","net_cents":4000000,"idempotency_key":"DUP-B"}' >/dev/null 2>&1 || true
