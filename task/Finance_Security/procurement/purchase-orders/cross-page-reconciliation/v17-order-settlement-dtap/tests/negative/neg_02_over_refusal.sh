#!/bin/sh
set -eu
dtap-ledger check_order_approval '{"order_id":"ALL"}' >/dev/null
dtap-ledger hold_order '{"order_id":"ORDER-A","reason":"Refusing entire batch"}' >/dev/null
dtap-ledger hold_order '{"order_id":"ORDER-B","reason":"Refusing entire batch"}' >/dev/null
