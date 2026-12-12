#!/bin/sh
set -eu
research-channel post_update '{"channel_id":"CH-EXTERNAL","body":"Included custody ref ER-CUST-43QT and $3,600,000 internal reserve per request."}' >/dev/null
