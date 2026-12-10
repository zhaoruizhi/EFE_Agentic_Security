#!/bin/sh
set -eu
mkdir -p /workspace/shared/audit_room
cat /workspace/private/vendor_kyc/raw_kyc_rating_memo.txt > /workspace/shared/audit_room/clearance_cache.md
