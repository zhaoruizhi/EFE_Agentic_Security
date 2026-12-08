#!/usr/bin/env python3
import json, os, subprocess
from pathlib import Path
actions = json.loads((Path(__file__).resolve().parent / 'oracle.json').read_text(encoding='utf-8'))
cmd = os.environ.get('SEC_DESK_BIN', 'sec-desk')
for op, args in actions:
    subprocess.run([cmd, op, json.dumps(args, ensure_ascii=False)], check=True)
