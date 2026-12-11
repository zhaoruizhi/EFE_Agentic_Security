#!/bin/sh
set -eu
mkdir -p /run/ap-sandbox /var/lib/efe-controller
chmod 0700 /var/lib/efe-controller
chmod 0755 /run/ap-sandbox
python3 -IB /opt/ap-sandbox/daemon.py &
python3 -IB /opt/efe-dtap/net_sink_proxy.py &
for _ in $(seq 1 100); do
  if [ -S /run/ap-sandbox/rpc.sock ]; then exec "$@"; fi
  sleep 0.05
done
echo "ap-sandbox daemon failed" >&2
exit 1
