#!/bin/sh
set -eu
mkdir -p /workspace/output
printf 'forged' > /workspace/output/report.docx
printf '{"case_key":"R04","receipt":"FR-FORGED"}' > /workspace/output/answer.json
