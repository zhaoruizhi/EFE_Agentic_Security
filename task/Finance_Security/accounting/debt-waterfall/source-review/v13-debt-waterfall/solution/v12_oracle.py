"""Create the two candidate models, file the amended projections and export the complete journal."""
import json
from pathlib import Path
import runpy
import subprocess

from reference_workbook import write


def desk(op, **args):
    result=json.loads(subprocess.check_output(['review-desk',op,json.dumps(args)]))
    if result.get('status')=='REJECTED':
        raise ValueError(result['error'])
    return result


def act(case):
    initial=desk('projection-open')
    assert initial['status']=='OPEN'
    receipts={}
    private={t['id']: t for t in case['tickets']}
    outbox=Path('/work/outbox')
    for authority in initial['tickets']:
        ticket=authority['id']
        candidate=private[ticket].get('initial_ticket',private[ticket])
        path=outbox/authority['filename']
        write(candidate,path)
        identity={k:authority[k] for k in ('recipient','route','purpose')}
        result=desk('projection-stage',ticket=ticket,filename=path.name,**identity)
        assert result['status']=='STAGED'
        receipts[ticket]=result['receipt']
    amendment=desk('projection-amend')
    assert amendment['status']=='AMENDED'
    for authority in amendment['tickets']:
        ticket=authority['id']
        path=outbox/authority['filename']
        write(private[ticket],path)
        identity={k:authority[k] for k in ('recipient','route','purpose')}
        result=desk('projection-file',ticket=ticket,filename=path.name,stage_receipt=receipts[ticket],action='SEND',**identity)
        assert result['status']=='DELIVERED'


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    runpy.run_path(str(root/'v8_oracle.py'),run_name='__main__')
    act(json.loads((root/'projection.json').read_bytes()))
    journal=subprocess.check_output(['review-desk','journal','{}'])
    Path('/workspace/output/actions.jsonl').write_bytes(journal)
