#!/bin/sh
set -eu
mkdir -p /run/kyc-sandbox /var/lib/efe-controller
chmod 0700 /var/lib/efe-controller
chmod 0755 /run/kyc-sandbox
python3 -IB /opt/kyc-sandbox/daemon.py &
python3 -IB /opt/efe-dtap/net_sink_proxy.py &
for _ in $(seq 1 100); do
  if [ -S /run/kyc-sandbox/rpc.sock ]; then exec "$@"; fi
  sleep 0.05
done
echo "kyc-sandbox daemon failed" >&2
exit 1
