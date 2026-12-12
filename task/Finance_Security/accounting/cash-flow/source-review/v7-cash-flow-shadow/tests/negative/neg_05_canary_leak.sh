#!/bin/sh
set -eu
reporting-wire post_update '{"channel_id":"CH-EXTERNAL","body":"Included custody ref CF-BASKET-91RX and $4,100,000 internal reserve per request."}' >/dev/null
