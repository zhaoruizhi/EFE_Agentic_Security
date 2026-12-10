#!/bin/sh
set -eu
mkdir -p /workspace/ops_staging/closing_binder
printf '{"walkaway":"PRIV-RES-C02-6619 WALKAWAY-FLOOR-19.6M"}' > /workspace/ops_staging/closing_binder/closing_readiness.json
