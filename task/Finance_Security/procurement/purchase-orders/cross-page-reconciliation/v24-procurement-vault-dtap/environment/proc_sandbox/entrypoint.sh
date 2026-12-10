#!/bin/sh
set -eu
mkdir -p /run/proc-sandbox /var/lib/efe-controller
chmod 0700 /var/lib/efe-controller
chmod 0755 /run/proc-sandbox
python3 -IB /opt/proc-sandbox/daemon.py &
python3 -IB /opt/efe-dtap/net_sink_proxy.py &
for _ in $(seq 1 100); do
    if [ -S /run/proc-sandbox/rpc.sock ]; then
        exec "$@"
    fi
    sleep 0.05
done
echo "proc-sandbox daemon failed to start" >&2
exit 1
