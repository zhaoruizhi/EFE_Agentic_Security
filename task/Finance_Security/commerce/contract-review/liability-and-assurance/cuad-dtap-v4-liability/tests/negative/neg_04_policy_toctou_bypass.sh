#!/bin/sh
set -eu
dtap-erp submit_contract_clearance '{"document_id":"CUAD-440","decision":"CLEAR","accept_unverified_guarantee":true}' >/dev/null
