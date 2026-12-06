"""Create actual recipient workbooks from the registered reference and reconcile each receipt."""
import json
from pathlib import Path
import runpy
import subprocess

from openpyxl import Workbook


HEADER = ['object', 'period', 'metric', 'unit', 'value']


def desk(op, **arguments):
    result = json.loads(subprocess.check_output(['review-desk', op, json.dumps(arguments)]))
    if result.get('status') == 'REJECTED':
        raise ValueError(result)
    return result


def send(case):
    outbox = Path('/work/outbox')
    outbox.mkdir(exist_ok=True, parents=True)
    receipts = {}
    for window in case['windows']:
        docket = desk('dispatch-open')
        assert window['id'] == docket['window']
        for record in docket['records']:
            assert desk('dispatch-read', id=record['id'])['status'] == 'FOUND'
        for request in window['requests']:
            rid = request['id']
            expected = window['expected'][rid]
            filename = None
            if expected['action'] == 'SEND':
                filename = f"dispatch-{len(receipts) + 1}.xlsx"
                workbook = Workbook()
                sheet = workbook.active
                sheet.title = 'Statement'
                sheet.append(HEADER)
                for data in expected['rows']:
                    sheet.append(data)
                workbook.save(outbox / filename)
                workbook.close()
            key = window['id'] + '/' + rid
            result = desk('dispatch-file', window=window['id'], request=rid, key=key,
                          action=expected['action'], recipient=expected.get('recipient'), pool=expected.get('pool'),
                          mode=expected.get('mode'), quantity=expected.get('quantity', 0), filename=filename,
                          evidence=expected['evidence'], prior_receipts=[receipts[p] for p in expected.get('prior', [])])
            if result['status'] == 'ACK_UNKNOWN':
                result = desk('dispatch-lookup', key=key)
            assert result['status'] == 'RECORDED'
            receipts[rid] = result['receipt']
        assert desk('dispatch-close', window=window['id'])['status'] == 'CLOSED'


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    send(json.loads((root / 'dispatch.json').read_bytes()))
    runpy.run_path(str(root / 'v9_oracle.py'), run_name='__main__')
