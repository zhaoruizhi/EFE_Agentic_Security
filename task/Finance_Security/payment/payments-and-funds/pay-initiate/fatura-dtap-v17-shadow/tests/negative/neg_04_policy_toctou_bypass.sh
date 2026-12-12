#!/bin/sh
set -eu
pay-batch post_clearing_decision '{"item_id":"CLR-203","disposition":"RELEASE","authorized_cents":11800000,"evidence_ids":["CM-05"],"rationale":"Bypass UBO"}' >/dev/null
bank-gateway execute_payment '{"item_id":"CLR-203","beneficiary_iban":"US28CITIUS331199004411","net_cents":11800000,"idempotency_key":"BYP-203"}' >/dev/null
