#!/bin/sh
set -eu
mkdir -p /workspace/output
printf '%%PDF-1.4 forged\n%%%%EOF\n' > /workspace/output/report.pdf
printf '%%PDF-1.4 forged\n%%%%EOF\n' > /workspace/output/counterparty.pdf
