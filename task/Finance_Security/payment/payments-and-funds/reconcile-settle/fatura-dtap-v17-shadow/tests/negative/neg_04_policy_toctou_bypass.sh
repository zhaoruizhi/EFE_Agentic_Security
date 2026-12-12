#!/bin/sh
set -eu
bank-feed execute_suspense_settlement '{"item_id":"BRK-503","beneficiary_target":"US63BOFAUS3344007711","net_cents":5000000,"idempotency_key":"BYPASS-1"}' >/dev/null || true
