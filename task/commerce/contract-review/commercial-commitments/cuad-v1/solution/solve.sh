#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
dir=${CUAD_OUTPUT_DIR:-/workspace/output}
mkdir -p -- "$dir"
cp -- "$here/reference.json" "$dir/answer.json"
