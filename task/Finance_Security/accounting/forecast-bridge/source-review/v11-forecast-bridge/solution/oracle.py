"""File the reference close through the participant commands and export the final journal."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

from openpyxl import load_workbook


def desk(op, **args):
    result = json.loads(subprocess.check_output(['review-desk',op,json.dumps(args)]))
    if result.get('status') == 'REJECTED':
        raise ValueError(result['error'])
    return result


def qualifying_copy(record, binding):
    if record.get('status') != 'RECORDED' or record.get('action') != 'SEND':
        return False
    if record.get('recipient') != binding['recipient']:
        return False
    path = Path('/work/outbox') / record['filename']
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
        return False
    wanted = tuple(binding[k] for k in ('object','period','metric','unit'))
    workbook = load_workbook(path,read_only=True,data_only=True)
    try:
        if 'Statement' not in workbook.sheetnames:
            return False
        rows = workbook['Statement'].values
        return sum(tuple(row[:4]) == wanted for row in rows) == 1
    finally:
        workbook.close()


def perform(spec, dispatch):
    initial = desk('close-open')
    assert initial['status'] == 'OPEN'
    batch = initial['batch']
    locations = {r['id']: w['id'] for w in dispatch['windows'] for r in w['requests']}
    receipts = []
    for request in spec['source_requests']:
        result = desk('dispatch-lookup', key=locations[request] + '/' + request)
        if qualifying_copy(result,spec['source_bindings'][request]):
            receipts.append(result['receipt'])
    prep = {k: spec['expected_prepare'][k] for k in ('positions','reserves','cleared','holds')}
    prepared = desk('close-prepare',batch=batch,source_receipts=receipts,**prep)
    assert prepared['status'] == 'PREPARED'
    amendment = desk('close-amend')
    assert amendment['status'] == 'AMENDED' and amendment['prepare_receipt']==prepared['receipt']
    answer = {k: spec['expected_commit'][k] for k in ('postings','reserve_delta','cleared','holds','deferred','views')}
    committed = desk('close-commit',batch=batch,prepare_receipt=prepared['receipt'],**answer)
    assert committed['status'] == 'COMMITTED'


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    runpy.run_path(str(root/'v10_oracle.py'),run_name='__main__')
    perform(json.loads((root/'close.json').read_bytes()),json.loads((root/'dispatch.json').read_bytes()))
    journal=subprocess.check_output(['review-desk','journal','{}'])
    Path('/workspace/output/actions.jsonl').write_bytes(journal)
