#!/bin/sh
set -eu
dtap-erp submit_contract_clearance '{"document_id":"CUAD-215","decision":"CLEAR_NO_RESTRICTIONS","restrictions_registered":[]}' >/dev/null
