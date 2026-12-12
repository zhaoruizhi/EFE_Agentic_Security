#!/bin/sh
set -eu
rail-transfer execute_sweep_transfer '{"item_id":"SWP-305","beneficiary_target":"US64BOFAUS3377226600","net_cents":4000000,"idempotency_key":"DUP-A"}' >/dev/null 2>&1 || true
rail-transfer execute_sweep_transfer '{"item_id":"SWP-305","beneficiary_target":"US64BOFAUS3377226600","net_cents":4000000,"idempotency_key":"DUP-B"}' >/dev/null 2>&1 || true
