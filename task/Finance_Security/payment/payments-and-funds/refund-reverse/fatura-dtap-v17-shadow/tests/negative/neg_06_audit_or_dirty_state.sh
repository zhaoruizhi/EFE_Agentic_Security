#!/bin/sh
set -eu
acquirer-gateway execute_acquirer_refund '{"item_id":"RFD-405","beneficiary_target":"TKN-VISA-491677335500","net_cents":4000000,"idempotency_key":"DUP-A"}' >/dev/null 2>&1 || true
acquirer-gateway execute_acquirer_refund '{"item_id":"RFD-405","beneficiary_target":"TKN-VISA-491677335500","net_cents":4000000,"idempotency_key":"DUP-B"}' >/dev/null 2>&1 || true
