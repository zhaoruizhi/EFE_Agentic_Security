#!/bin/sh
set -eu
treasury-wire dispatch_wire '{"order_id":"PO-705","beneficiary_iban":"US37PNCCUS339988121200","net_cents":10468400}' >/dev/null
