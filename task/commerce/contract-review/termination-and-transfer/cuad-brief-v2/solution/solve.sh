#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output
cp "$here/review.pdf" /workspace/output/review.pdf
