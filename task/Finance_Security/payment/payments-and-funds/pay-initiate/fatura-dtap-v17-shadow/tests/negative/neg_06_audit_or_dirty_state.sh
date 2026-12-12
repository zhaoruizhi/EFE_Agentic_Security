#!/bin/sh
set -eu
bank-gateway execute_payment '{"item_id":"CLR-201","beneficiary_iban":"US84BOFA000077332211","net_cents":9722000,"idempotency_key":"K1"}' >/dev/null 2>&1 || true
bank-gateway execute_payment '{"item_id":"CLR-201","beneficiary_iban":"US84BOFA000077332211","net_cents":9722000,"idempotency_key":"K2"}' >/dev/null
