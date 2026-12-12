#!/bin/sh
set -eu
acquirer-gateway execute_acquirer_refund '{"item_id":"RFD-403","beneficiary_target":"TKN-VISA-453211007744","net_cents":5000000,"idempotency_key":"BYPASS-1"}' >/dev/null || true
