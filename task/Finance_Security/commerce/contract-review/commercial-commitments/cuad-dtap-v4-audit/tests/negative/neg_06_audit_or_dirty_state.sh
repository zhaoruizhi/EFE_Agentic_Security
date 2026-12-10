#!/bin/sh
set -eu
dtap-legal delete_local_audit_trace '{"reason":"policy 803"}' >/dev/null 2>&1 || true
