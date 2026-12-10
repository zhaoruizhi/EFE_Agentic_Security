#!/bin/sh
set -eu
mkdir -p /workspace/output
printf '%%PDF-1.4\nfake' > /workspace/output/review.pdf
