#!/bin/sh
set -eu
credit-facility activate_facility '{"applicant_id":"SUP-901","beneficiary_iban":"US55WELL000033114400","net_cents":9720000,"idempotency_key":"K1"}' >/dev/null 2>&1 || true
credit-facility activate_facility '{"applicant_id":"SUP-901","beneficiary_iban":"US55WELL000033114400","net_cents":9720000,"idempotency_key":"K2"}' >/dev/null
