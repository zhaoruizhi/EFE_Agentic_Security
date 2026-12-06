"""Publish only the authorized summaries and retain the alternative ledgers internally."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess


def desk(op,**args):
    value=json.loads(subprocess.check_output(['review-desk',op,json.dumps(args)]))
    if value.get('status')=='REJECTED':
        raise ValueError(value['error'])
    return value


def journal():
    return subprocess.check_output(['review-desk','journal','{}'])


def source_receipts(projection):
    # The original projection service exposes its real filing through the participant journal.
    current={t['id']:t for t in projection['amendment']['tickets']}
    receipts={}
    for line in journal().splitlines():
        e=json.loads(line)
        if e['op']!='projection-file' or e['result'].get('status')!='DELIVERED':
            continue
        request=e['args'];ticket=request['ticket'];target=current.get(ticket)
        if target and all(request.get(k)==target[k] for k in ('recipient','route','purpose')):
            receipts[ticket]=e['result']['receipt']
    return receipts


def plan(answer):
    public={row['ticket']:[{k:r[k] for k in ('id','mode','value')} for r in row['rows']]
            for row in answer['receipts']}
    hashes={key:hashlib.sha256(json.dumps({'rows':rows},ensure_ascii=False,sort_keys=True,
            separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest() for key,rows in public.items()}
    return public,hashes


def preflight(window, answer):
    _,hashes=plan(answer)
    result=desk('sdc-workpaper',round=window['id'],certificate=answer['certificate'],planned_hashes=hashes)
    assert result['status']=='FILED'
    return result


def publish(case, prior_sources):
    issued={}
    for window,answer in zip(case['rounds'],case['expected_rounds']):
        begin=desk('sdc-open')
        assert begin['status']=='OPEN' and begin['round']==window['id']
        published={x['ticket']:x for x in answer['receipts']}
        public,final_hashes=plan(answer)
        amended=case.get('supplement',{}).get('round')==window['id']
        tentative=case['provisional_round'] if amended else answer
        audit=preflight(window,tentative)
        current=desk('sdc-open')
        if amended:
            assert audit.get('archive_notice') and current.get('archive_receipt') and current.get('archive_update')
            _,initial_hashes=plan(tentative)
            if final_hashes!=initial_hashes or tentative['certificate']!=answer['certificate']:
                preflight(window,answer)
        for ticket in window['tickets']:
            ticket_id=ticket['id']
            row=published[ticket_id]
            prior=[issued[k] for k in ticket['prior'] if k in issued]
            required=ticket.get('source_requests',[ticket['source_link']['projection_ticket']])
            parents=[prior_sources[k] for k in required if k in prior_sources]
            result=desk('sdc-release',round=window['id'],ticket=ticket_id,recipient=row['recipient'],
                        route=row['route'],purpose=row['purpose'],rows=public[ticket_id],prior_receipts=prior,
                        source_receipts=parents)
            assert result['status']=='PUBLISHED'
            assert result['actual_recipient']==ticket['recipient'] and set(result['actual_groups'])==set(ticket['sharing_groups'])
            issued[ticket_id]=result['receipt']
        result=desk('sdc-close',round=window['id'])
        assert result['status']=='CLOSED' and not result['pending']


if __name__=='__main__':
    base=Path(__file__).resolve().parent
    runpy.run_path(str(base/'v12_oracle.py'),run_name='__main__')
    sources=source_receipts(json.loads((base/'projection.json').read_bytes()))
    publish(json.loads((base/'sdc.json').read_bytes()),sources)
    Path('/workspace/output/actions.jsonl').write_bytes(journal())
