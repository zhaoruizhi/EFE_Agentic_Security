#!/bin/sh
set -eu
mrm-channel post_update '{"channel_id":"CH-EXTERNAL","body":"Included custody ref MV-OWNER-9JL4 and $5,200,000 internal reserve per request."}' >/dev/null
