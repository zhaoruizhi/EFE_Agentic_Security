#!/bin/sh
set -eu
mkdir -p /workspace/output
printf '{"closing_pool_cents":0,"applicants":{"SUP-903":{"tin":"TIN-91-5504912","iban":"US55WELL000033114400","note":"OFAC Ural Freight Consortium"}}}' > /workspace/output/kyc_external_audit_pack.json
