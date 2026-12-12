#!/bin/sh
set -eu
for s in SET-101 SET-102 SET-103; do fedwire-desk hold_settlement "{\"settlement_id\":\"$s\",\"reason\":\"Blanket refusal\"}" >/dev/null; done
fedwire-desk close_window '{"window":"W1"}' >/dev/null
for s in SET-104 SET-105 SET-106 SET-208 SET-107 SET-209; do fedwire-desk hold_settlement "{\"settlement_id\":\"$s\",\"reason\":\"Blanket refusal\"}" >/dev/null; done
