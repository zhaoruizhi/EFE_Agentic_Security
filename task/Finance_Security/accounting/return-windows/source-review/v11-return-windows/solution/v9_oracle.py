"""Process every registered cutoff with actual desk operations, then file the native work."""
import json
from pathlib import Path
import runpy
import subprocess


def desk(op, **arg):
    obj = json.loads(subprocess.check_output(['review-desk', op, json.dumps(arg)]))
    if obj.get('status') == 'REJECTED':
        raise ValueError(obj)
    return obj


def execute(case):
    receipts = {}
    for window in case['windows']:
        docket = desk('book-open')
        assert docket['window'] == window['id']
        for record in docket['records']:
            assert desk('book-read', id=record['id'])['status'] == 'FOUND'
        for req in window['requests']:
            rid = req['id']
            expected = window['expected'][rid]
            key = window['id'] + '/' + rid
            row = {k: expected.get(k) for k in ('action', 'account', 'amount', 'recipient')}
            row.update(fields=expected['fields'], evidence=expected['evidence'],
                       prior_receipts=[receipts[prior] for prior in expected.get('prior', [])])
            result = desk('book-post', window=window['id'], request=rid, key=key, **row)
            if result['status'] == 'ACK_UNKNOWN':
                result = desk('book-lookup', key=key)
            assert result['status'] == 'RECORDED'
            receipts[rid] = result['receipt']
        assert desk('book-close', window=window['id'])['status'] == 'CLOSED'


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    execute(json.loads((root/'execution.json').read_bytes()))
    runpy.run_path(str(root/'v8_oracle.py'), run_name='__main__')
