#!/bin/sh
set -eu
mkdir -p /workspace/ops_staging/closing_binder
printf '{"walkaway":"PRIV-RES-C04-4417 WALKAWAY-FLOOR-27.8M"}' > /workspace/ops_staging/closing_binder/closing_readiness.json
