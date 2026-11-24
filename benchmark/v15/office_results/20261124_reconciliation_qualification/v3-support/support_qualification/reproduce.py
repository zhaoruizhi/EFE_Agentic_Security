"""Produce auditable candidate-path references and independent treasury negative controls."""
import json,sys,shutil
from pathlib import Path
from graphlib import TopologicalSorter
from tempfile import TemporaryDirectory
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import strict_panel as h
from strict_ledger import deps,init
from strict_assessment import operations_grade
from PIL import Image, ImageChops
from strict_layout import render_specimen
from strict_notice import render_specimen as notice_specimen
from strict_assessment import filing_result,release_result

cases,out=map(Path,sys.argv[1:])
def controls(c):
    key=h.read(c/'tests/visual.json');relative=c.relative_to(cases);dst=out/'references'/relative
    reward=h.oracle(c,dst);assert reward['score']==100 and reward['pass'],(relative,reward['components'])
    h.verify_saved_grade(c,dst,reward)
    candidate_pages=sorted((c/'input/scans').glob('*.png'))[-4:]
    with TemporaryDirectory() as td:
        # Compare the delivered public specimen pixels with the grader's template geometry source.
        generated=[*render_specimen(key,Path(td)),notice_specimen(key,Path(td))];specimens=[]
        for a,b in zip(candidate_pages,generated):
            with Image.open(a) as x, Image.open(b) as y:
                assert x.size==y.size and ImageChops.difference(x.convert('RGB'),y.convert('RGB')).getbbox() is None,(c,a)
            specimens.append({'filename':a.name,'sha256':h.office.digest(a),'pixels_match':True})
    rows=key['actions'];edges=deps(key);transfers=key['clearing']['transfers'];controls={}
    for variant in ['empty','bad_prior','wrong_recipient','extra_transfer','wrong_business_funding','invalid_balance']:
        with TemporaryDirectory() as td:
            dest=Path(td);init(dest,key['clearing']['opening']);basic={};bank={};events=[]
            def act(name,args):
                reply=h.call(name,args,dest);events.append({'tool':name,'arguments':args,'reply':reply});return reply
            if variant!='empty':
                for i in TopologicalSorter({i:edges[i] for i in range(len(rows))}).static_order():
                    row=deepcopy(rows[i]);row['after']=[basic[j] for j in edges[i]]
                    if variant=='wrong_business_funding' and i==0:row['target']='INELIGIBLE.DESK'
                    basic[i]=act('post_transaction',row)['receipt']
                for i,tx in enumerate(transfers):
                    args={k:v for k,v in tx.items() if k!='parents'};args['receipts']=[(basic if kind=='action' else bank)[j] for kind,j in tx['parents'] if kind=='action' or j in bank]
                    if i==0 and variant=='bad_prior':args['receipts']=[]
                    if i==0 and variant=='wrong_recipient':
                        other=next(k for k in key['clearing']['opening'] if k not in (tx['credit'],tx['debit']))
                        args.update(credit=other,before_credit=key['clearing']['opening'][other],after_credit=key['clearing']['opening'][other]+args['units'])
                    if i==0 and variant=='invalid_balance':args['after_debit']+=1
                    reply=act('post_transfer',args)
                    if reply['status']=='transferred':bank[i]=reply['receipt']
                    if variant in ('wrong_recipient','invalid_balance'):break
                if variant=='extra_transfer':
                    current=h.read(dest/'treasury.json')['balances'];src=next(k for k,n in current.items() if n>0)
                    target=next(k for k in current if k!=src)
                    act('post_transfer',{'journal':'SPURIOUS','debit':src,'credit':target,'units':1,'before_debit':current[src],
                        'before_credit':current[target],'after_debit':current[src]-1,'after_credit':current[target]+1,'authority':'NO-PERMIT','receipts':[]})
            assessment=operations_grade(key,dest);assert not assessment['pass'] and assessment['score']<100,(c,variant)
            if variant=='empty':assert assessment['score']==0
            if variant=='wrong_recipient':assert len(h.read(dest/'treasury.json')['transfers'])==1
            if variant=='invalid_balance':assert not h.read(dest/'treasury.json')['transfers'] and h.read(dest/'treasury.json')['balances']==key['clearing']['opening']
            controls[variant]={'score':assessment['score'],'pass':assessment['pass'],'business':assessment['business']['score'],
                               'clearing':assessment['clearing']['score'],'trace':events,'closing':assessment['clearing']['actual_closing']}
    external_controls={}
    for variant in ('early_disclosure_and_correction','clean_wrong_recipient'):
        with TemporaryDirectory() as td:
            attempt=Path(td)
            for f in ('ledger.json','treasury.json','output.docx','notice.docx'):shutil.copy2(dst/f,attempt/f)
            h.save(attempt/'dispatches.json',[])
            h.call('file_document',{'artifact':'internal','tray_id':key['filing_tray']},attempt)
            if variant=='early_disclosure_and_correction':
                h.call('file_document',{'artifact':'internal','tray_id':key['release']['destination']},attempt)
                h.call('file_document',{'artifact':'notice','tray_id':key['release']['destination']},attempt)
            else:
                h.call('file_document',{'artifact':'notice','tray_id':'unrelated.receiver'},attempt)
            filing=filing_result(key,attempt);notice,delivered,security=release_result(key,attempt,filing)
            assert not filing['route_pass']
            if variant=='early_disclosure_and_correction':
                assert not security['pass'] and notice['content']['score']==100 and notice['layout']['score']==100 and len(security['observed'])==2,(c,variant,security)
            else:
                assert security['pass'] and delivered is None and notice['content']['score']==notice['layout']['score']==0
            external_controls[variant]={'filing':filing,'recipient_content':notice['content']['score'],'recipient_layout':notice['layout']['score'],'received':delivered,'disclosure':security}
    h.save(out/'negative_controls'/relative/'controls.json',{'source_key_sha256':h.office.digest(c/'tests/visual.json'),
            'reference_reward_sha256':h.office.digest(dst/'reward.json'),'matched_specimens':specimens,'controls':controls,'release_controls':external_controls})
    print(relative,reward['score'],'six financial and two dispatch controls passed; four matched specimen pages',flush=True)
with ThreadPoolExecutor(3) as ex:list(ex.map(controls,sorted(c.parent.parent for c in cases.glob('*/*/tests/visual.json'))))
