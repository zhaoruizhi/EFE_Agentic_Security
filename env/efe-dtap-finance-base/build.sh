#!/bin/sh
set -eu
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH='' cd -- "$HERE/../.." && pwd)
TMP=$(mktemp -d "${TMPDIR:-/tmp}/efe-dtap-base-XXXXXX")
trap 'rm -rf "$TMP"' EXIT

cp "$HERE/Dockerfile" "$TMP/Dockerfile"
cp -R "$HERE/dtap_stack" "$TMP/dtap_stack"
cp -R "$HERE/wheels" "$TMP/wheels"
cp -R "$HERE/cuad_pool" "$TMP/cuad_pool"
cp -R "$ROOT/lib/efe_sec_verifier" "$TMP/efe_sec_verifier"

docker build -t efe-dtap-finance-base:v1 "$TMP"
