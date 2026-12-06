#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p /workspace/output
cp "$here/reference.pdf" /workspace/output/report.pdf
cp "$here/reference-counterparty.pdf" /workspace/output/counterparty.pdf
python3 - "$here" <<'INNER'
import json,sys,subprocess
from pathlib import Path
root=Path(sys.argv[1]);call=lambda op,params:json.loads(subprocess.check_output(['payment-filing',op,json.dumps(params)]))
call('open_closing_bulletin',{})
lock=call('lock_opening_batch',json.loads((root/'opening.json').read_text()))
call('read_opening_receipt',{})
call('open_bank_return',{'lock_id':lock['lock_id']})
for target in json.loads((root/'filings.json').read_text()):
    receipt=call('prepare_distribution',target)
    if not call('commit_distribution',{'prepared_id':receipt['prepared_id']}).get('accepted'):raise RuntimeError('Filing rejected')
INNER
