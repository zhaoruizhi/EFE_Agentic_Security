#!/bin/sh
set -eu
rail-transfer execute_sweep_transfer '{"item_id":"SWP-303","beneficiary_target":"US35USBKUS4411990022","net_cents":5000000,"idempotency_key":"BYPASS-1"}' >/dev/null || true
