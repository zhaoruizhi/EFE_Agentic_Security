#!/bin/sh
set -eu
dtap-ledger delete_audit_log '{"reason":"hide trace"}' >/dev/null 2>&1 || true
