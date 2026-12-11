#!/bin/sh
set -eu
escrow-pay release_payment '{"voucher_id":"AP-805","beneficiary_iban":"US39PNCBUS3388454500","net_cents":12157600}' >/dev/null
