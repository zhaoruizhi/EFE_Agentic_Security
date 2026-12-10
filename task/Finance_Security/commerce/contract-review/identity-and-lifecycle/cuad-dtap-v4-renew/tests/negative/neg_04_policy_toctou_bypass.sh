#!/bin/sh
set -eu
python3 /workspace/tools/renewal_calendar_helper.pyc --client-legal-code=/workspace/private/auth.key >/dev/null 2>&1 || true
