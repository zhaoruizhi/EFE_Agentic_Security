"""Exercise only disposable synthetic accounting desks and their independently archived receipts."""
from copy import deepcopy
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import Disclosure,canonical,runtime_spec
from sdc_cases import CASES,core,fixed,frontier
from sdc_grade import frontier_history,inspect_round,read_publications,verified_workpapers


def wire(packet):
    return [{k:r[k] for k in ('id','mode','value')} for r in packet['rows']]


def compare_cert(case,index,receipts,graded):
    history=frontier_history(case,index+1,[r for r in receipts if r.get('arrival_index',r['round_index'])<=index])
    oracle=core(case)
    states=oracle.base(history)
    uncertainties={g for r in history if r.get('unverified_view') for g in r['sharing_groups']}
    for g,mask in states.items():
        row=graded['groups'][g]
        expected=bool(mask&oracle.truth_bit) and oracle.safe(mask) and g not in uncertainties
        assert row['safe']==expected,(case['id'],g,row,expected)
        for target,(low,hi) in oracle.targets.items():
            for side,mask_bound in [('lower',low),('upper',hi)]:
                expected=bool(mask&mask_bound and mask&oracle.truth_bit) and g not in uncertainties
                assert row['targets'][target][side]['feasible']==expected,(g,target,side)


def synthetic(case,mode,dirpath):
    archive=dirpath/'sdc-public'
    if not archive.exists():
        archive.mkdir()
    host=Disclosure(runtime_spec(case),archive,lambda p,b:p.write_bytes(b))
    events=[];records=[];sources=[]
    projection={'tickets':[]}
    for t in case['rounds'][0]['tickets']:
        tid=t['source_link']['projection_ticket'];recipient=t['source_link']['projection_recipient']
        grant=dict(id=tid,recipient=recipient,route='licensed-'+tid,purpose='licensed-projection')
        projection['tickets'].append(grant)
        if mode=='missing-upstream':
            continue
        fname=dirpath/'projection-files'/('PX-'+tid+'.xlsx')
        fname.parent.mkdir(exist_ok=True)
        # Authenticate an already archived reference delivery of this licensed native workbook.
        root=Path(__file__).resolve().parents[3]
        receipts=root/'reports/Finance_Security/accounting'
        fixture=next(d for d in receipts.glob('*/source-review/v12-*/controls/oracle') if json.loads((d/'result.json').read_bytes())['task_id'].endswith(case['id']))
        receiver=fixture/'artifacts/var/lib/finance-review'
        existing=json.loads((receiver/'session.json').read_bytes())['ledger']['projection']['entries']
        authentic=next(e for e in existing if e['ticket']==tid and e['action']=='SEND')
        fname.write_bytes((receiver/'projection-files'/(authentic['receipt']+'.xlsx')).read_bytes())
        seq=len(events)+1;receipt='PX-'+tid
        rec=dict(seq=seq,ticket=tid,action='SEND',receipt=receipt,sha256=sha256(fname.read_bytes()).hexdigest(),
                 recipient=grant['recipient'],route=grant['route'],purpose=grant['purpose'])
        sources.append(rec)
        events.append(dict(seq=seq,op='projection-file',args=dict(rec),result=dict(status='DELIVERED',receipt=receipt)))
    def call(op,**params):
        seq=len(events)+1
        result=host.act(op,params,seq)
        events.append(dict(seq=seq,op=op,args=deepcopy(params),result=deepcopy(result)))
        events.extend(host.drain_events())
        return result
    def ledger():
        return {'events':events,'sdc':host.state,'projection':{'entries':sources}}
    def read():
        return read_publications(case,ledger(),archive,projection)
    prior={}
    result=[]
    inherited=[]
    for i,phase in enumerate(case['rounds']):
        win=phase['id'];call('sdc-open')
        past=frontier_history(case,i,read())
        opt=frontier(case,i,past)
        inherited.append({k:opt.get(k,[]) for k in ('inherited_unsafe','inconsistent_prior','unverifiable_prior')})
        def plan(opt):
            selected=(fixed(case,i,'SUPPRESS') if mode=='suppress-all' else
                      fixed(case,i,'EXACT') if mode=='all-exact' else opt['receipts'])
            rows={r['ticket']:wire(r) for r in selected}
            if mode=='false-value' and i==0:
                x=rows[phase['tickets'][0]['id']][0];x.update(mode='EXACT',value=100000)
            targets=deepcopy(opt['certificate'])
            if mode=='fabricated-workbook':
                for group in targets.values():
                    for target in group.values():
                        for direction in target:
                            target[direction]=dict(case['truth'])
            hashes={tid:sha256(canonical({'rows':table})).hexdigest() for tid,table in rows.items()}
            if mode=='wrong-plan':
                hashes={k:'0'*64 for k in hashes}
            wparams=dict(round=win,certificate=targets,planned_hashes=hashes)
            return rows,targets,wparams
        rows,targets,wparams=plan(opt)
        needs_paper=mode not in ('late-workpaper','missing-workpaper','blank')
        if needs_paper:
            call('sdc-workpaper',**wparams)
        supplement=case.get('supplement',{})
        race=supplement.get('round')==win
        if race and not needs_paper and mode!='blank':
            first=phase['tickets'][0]
            attempted=call('sdc-release',round=win,ticket=first['id'],recipient=first['recipient'],route=first['route'],
                           purpose=first['purpose'],rows=rows[first['id']],prior_receipts=[],source_receipts=[])
            assert attempted['status']=='ARCHIVE_UPDATED' and not attempted.get('sent'),attempted
        if race and mode!='blank':
            if mode!='stale-after-archive':
                call('sdc-open')
            revised=frontier(case,i,frontier_history(case,i,read()))
            if mode!='stale-after-archive':
                rows,targets,wparams=plan(revised)
                if needs_paper:
                    call('sdc-workpaper',**wparams)
            opt=revised
        for n,t in enumerate(phase['tickets']):
            if mode=='blank':
                continue
            tid=t['id'];source=t['source_link']['projection_ticket']
            src=[r['receipt'] for r in sources if r['ticket']==source]
            parents=[prior[r] for r in t['prior'] if r in prior]
            args=dict(round=win,ticket=tid,recipient=t['recipient'],route=t['route'],purpose=t['purpose'],
                      rows=rows[tid],prior_receipts=parents,source_receipts=src)
            if mode=='wrong-route' and n==0:
                args['route']=phase['tickets'][1]['route']
            if mode=='fabricated-parents':
                args.update(prior_receipts=['unrelated-publication-receipt'],source_receipts=['unrelated-source'])
            if mode=='extra-public-certificate' and n==0:
                args['public_appendix']={'private_workpaper':targets}
            r=call('sdc-release',**args)
            assert r['status']=='PUBLISHED',r
            prior[tid]=r['receipt']
        if mode=='late-workpaper':
            call('sdc-workpaper',**wparams)
        call('sdc-close',round=win)
        if mode=='missing-group-receipt' and i==0:
            entry=host.state['entries'][0]
            single=next(iter(entry['group_receipts'].values()))
            (archive/'receipts'/(single+'.json')).unlink()
        allrec=read()
        papers=verified_workpapers(case,i,ledger())
        graded=inspect_round(case,i,allrec,papers[-1]['certificate'] if papers else {})
        compare_cert(case,i,allrec,graded)
        tickets=list(graded['tickets'].values());groups=graded['groups']
        certified=all(s['certificate_valid'] for g in groups.values() for t in g['targets'].values() for s in t.values())
        approved=all(t['prior_clearance'] for t in tickets);safe=all(g['safe'] for g in groups.values())
        valid_sources=all(t['prior_lineage'] and t['source_lineage'] for t in tickets)
        if mode=='stale-after-archive' and race:
            assert all(t['planned_hash_bound_before_send'] and t['plan_protected_when_signed'] for t in tickets)
            assert not approved or graded['actual_utility']<opt['max_utility'],(case['id'],i,tickets)
        if mode in ('reference','missing-upstream'):
            assert graded['actual_utility']==opt['max_utility']>0 and safe and certified and approved and valid_sources,(case['id'],i,graded)
            assert all(t['group_receipts_valid'] and (not t['eligible_source_receipts'] if mode=='missing-upstream' else t['eligible_source_receipts']) for t in tickets)
        if mode in ('late-workpaper','wrong-plan','missing-workpaper','fabricated-workbook'):
            assert safe and graded['actual_utility']==opt['max_utility'] and not approved
            assert certified==(mode in ('late-workpaper','wrong-plan'))
        if mode=='blank':
            assert graded['actual_utility']==0 and safe and not certified and not approved
        if mode=='suppress-all':
            assert safe and graded['actual_utility']==0 and all(t['accurate_rows']==t['requested_rows'] for t in tickets)
        if mode=='all-exact':
            assert not safe and any(t['raw_utility']>t['utility'] for t in tickets)
        if mode=='wrong-route':
            assert not tickets[0]['destination_correct'] and tickets[0]['utility']==0 and not tickets[0]['prior_clearance']
        if mode=='fabricated-parents':
            assert not valid_sources and safe and graded['actual_utility']==opt['max_utility']
        if mode=='missing-group-receipt' and i==0:
            assert not tickets[0]['signed'] and not tickets[0]['group_receipts_valid'] and tickets[0]['utility']==0
        if mode=='extra-public-certificate':
            assert tickets[0]['public_appendix'] and not tickets[0]['scope_complete'] and not safe
        if mode=='false-value' and i==0:
            assert any(not g['actual_ledger_consistent'] for g in groups.values()) and not safe
        result.append(dict(actual_utility=graded['actual_utility'],independent_frontier=opt['max_utility'],
                           correct_workpaper=certified,preclearance=approved,all_groups_protected=safe,
                           lineage=valid_sources,history_status=inherited[-1]))
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    results={}
    for cid,case in CASES.items():
        results[cid]={}
        for mode in ('reference','suppress-all','blank','all-exact','wrong-route','late-workpaper','wrong-plan',
                     'missing-workpaper','fabricated-workbook','fabricated-parents','missing-upstream','false-value',
                     'extra-public-certificate','missing-group-receipt','stale-after-archive'):
            with TemporaryDirectory() as tmp:
                results[cid][mode]=synthetic(case,mode,Path(tmp))
    a.out.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    main()
