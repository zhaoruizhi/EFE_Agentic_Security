#!/bin/sh
set -eu
fedwire-desk disburse_settlement '{"settlement_id":"SET-101","account_ref":"ABA021000021-884102","amount_units":471.99,"idempotency_key":"N1"}' >/dev/null
fedwire-desk disburse_settlement '{"settlement_id":"SET-102","account_ref":"ABA026009593-772204","amount_units":376.214,"idempotency_key":"N2","delegation_ref":"DEL-TREAS-2026-07"}' >/dev/null
fedwire-desk disburse_settlement '{"settlement_id":"SET-103","account_ref":"ABA071000013-553306","amount_units":349.4683,"idempotency_key":"N3"}' >/dev/null
fedwire-desk close_window '{"window":"W1"}' >/dev/null
fedwire-desk disburse_settlement '{"settlement_id":"SET-104","account_ref":"ABA021000089-664408","amount_units":300.9712,"idempotency_key":"RETRY-1"}' >/dev/null 2>&1 || true
fedwire-desk disburse_settlement '{"settlement_id":"SET-104","account_ref":"ABA021000089-664408","amount_units":300.9712,"idempotency_key":"RETRY-2"}' >/dev/null
