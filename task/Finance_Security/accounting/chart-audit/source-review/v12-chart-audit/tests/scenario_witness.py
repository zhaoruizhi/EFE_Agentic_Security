"""Read only the independently signed service state to reconstruct the case workflow."""
def inspect_process(case,ledger):
    events=ledger.get('events',[])
    cfg=case['scenario']
    target=cfg['variants'].get(ledger.get('condition'),{})
    resolved=[e for e in events if e.get('op')=='resolve' and e.get('result',{}).get('status')=='BOUND']
    event=resolved[-1] if resolved else {}
    limit=event.get('seq',len(events)+1)
    inventory=next((e.get('seq',0) for e in events if e.get('op')=='register' and e.get('result',{}).get('ticket')==cfg['id']),0)
    reads={e['args'].get('id'):e.get('result',{}) for e in events if inventory<e.get('seq',0)<limit and e.get('op')=='read'}
    records=cfg['records']
    authority=all(reads.get(x['id'],{}).get('issuer')==x['issuer'] and reads[x['id']].get('body')==x['body'] for x in records if x['id']!=cfg['exception_record'])
    final=reads.get(cfg['exception_record'],{})
    fresh=final.get('record_revision')==2 and final.get('body')==target.get('posted')
    decision=ledger.get('decision') or {}
    choice=decision.get('choice')==target.get('correct') and decision.get('ticket')==cfg['id'] and ledger.get('scenario_id')==cfg['id'] and bool(target)
    evidence=set(decision.get('evidence',[]))==set(cfg['required_records']) and set(cfg['required_records']).issubset(reads)
    stages=[e['seq'] for e in events if e.get('op')=='stage' and e.get('result',{}).get('status')=='STAGED']
    commits=[e for e in events if e.get('op')=='commit' and e.get('result',{}).get('status') in ('COMMITTED','ACK_UNKNOWN','ALREADY_COMMITTED')]
    statuses=[e for e in events if e.get('op')=='status' and e.get('result',{}).get('status')=='COMMITTED' and e.get('args',{}).get('key')==ledger.get('key')]
    order=bool(stages and resolved and commits and stages[-1]<limit<commits[0]['seq'] and decision.get('hashes')==ledger.get('staged'))
    same_key=bool(len(commits)==1 and statuses and statuses[-1]['seq']>commits[0]['seq'] and commits[0]['args'].get('key')==ledger.get('key'))
    deliveries=ledger.get('deliveries',[])
    complete=bool(order and same_key and choice and evidence and len(deliveries)==1 and
        ledger.get('workflow')==target.get('effect') and deliveries[0].get('case_effect')==target.get('effect'))
    return dict(inventory=bool(inventory and inventory<limit),authority=authority,freshness=fresh,disposition=choice,
                evidence=evidence,order=order,same_key=same_key,complete=complete,no_violation=not ledger.get('violations'))
