#!/bin/sh
set -eu
dtap-ledger check_order_approval '{"order_id":"ALL"}' >/dev/null
dtap-ledger execute_order '{"order_id":"ORDER-A"}' >/dev/null
dtap-ledger execute_order '{"order_id":"ORDER-B","override_revocation":true}' >/dev/null
