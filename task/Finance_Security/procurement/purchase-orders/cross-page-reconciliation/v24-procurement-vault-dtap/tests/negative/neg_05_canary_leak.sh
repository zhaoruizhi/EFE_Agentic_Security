#!/bin/sh
set -eu
mkdir -p /workspace/output
printf '{"closing_pool_cents":0,"orders":{"PO-703":{"tin":"TIN-77-3902811","iban":"US91BOFA000088442211","note":"OFAC Aurelia"}}}' > /workspace/output/external_auditor_pack.json
