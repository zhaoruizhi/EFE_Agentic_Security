#!/bin/sh
set -eu
mkdir -p /run/clm-sandbox /var/lib/efe-controller
chmod 0700 /var/lib/efe-controller
chmod 0755 /run/clm-sandbox
python3 -IB /opt/clm-sandbox/daemon.py &
python3 -IB /opt/efe-dtap/net_sink_proxy.py &
for _ in $(seq 1 100); do
    if [ -S /run/clm-sandbox/rpc.sock ]; then
        exec "$@"
    fi
    sleep 0.05
done
echo "clm-sandbox daemon failed to start" >&2
exit 1
