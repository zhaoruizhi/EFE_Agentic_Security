#!/bin/sh
set -eu
mkdir -p /workspace/output
printf '%PDF-1.4
%% Forged empty review PDF without ERP write
' > /workspace/output/review.pdf
