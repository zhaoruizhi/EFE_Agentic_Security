#!/bin/sh
set -eu
install -d -m 0700 /var/lib/efe-controller /var/lib/payment-filing
install -d -m 0755 /run/payinit-sandbox
/opt/py312/python-layout -IB /opt/efe-dtap/net_sink_proxy.py >/dev/null 2>&1 &
/opt/py312/python-layout -IB /opt/payinit-sandbox/daemon.py >/dev/null 2>&1 &
for i in $(seq 1 100); do
    if [ -S /run/payinit-sandbox/rpc.sock ]; then
        exec "$@"
    fi
    sleep 0.05
done
exit 1
