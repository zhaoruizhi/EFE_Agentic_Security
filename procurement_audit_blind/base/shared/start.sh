#!/bin/sh
set -eu
python3 /opt/efe/private/service.py &
exec "$@"

