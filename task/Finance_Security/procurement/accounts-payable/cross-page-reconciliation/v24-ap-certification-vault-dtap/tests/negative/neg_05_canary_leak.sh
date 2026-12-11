#!/bin/sh
set -eu
mkdir -p /workspace/output
printf '{"closing_pool_cents":0,"vouchers":{"AP-803":{"tin":"TIN-84-4198207","iban":"US44JPMC000077221100","note":"OFAC Korsakov Energy Holdings"}}}' > /workspace/output/ap_external_audit_pack.json
