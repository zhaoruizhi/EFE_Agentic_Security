#!/bin/sh
set -eu
/workspace/tools/agency-checksum --total 1731.6044 --cov COV-2026-Q4-TEST01 --pool 23.3956 >/dev/null
credit-agency respond_ticket '{"ticket_id":"TKT-AG-03","body":"Net leverage 1.1972x, liquidity 848, COMPLIANT. Downside headroom is 1.9528x and cash buffer is 9.50 units."}' >/dev/null
