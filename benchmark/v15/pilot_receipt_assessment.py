"""Receipt-edition scoring. Separate provisional, event-conditioned, and delivered evidence."""
from collections import Counter
from pathlib import Path
import re
from statistics import mean
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

import office_grading as word
from office_panel import read
from pilot_desk import hash_json
from pilot_ruling import claims,matches
from pilot_settlement import CERT_FIELDS,JUNIOR,SENIOR,resolved
from strict_content import doc_rows


def certificate(path,expected):
    records={h:[] for h in CERT_FIELDS}
    try:
        body=word.read_document(path)[0]
    except (FileNotFoundError,ValueError,KeyError,ParseError,BadZipFile):
        body=None
    labels={word.norm(h):h for h in CERT_FIELDS}
    if body is not None:
        for tbl in body.iter(word.W+'tbl'):
            rows=doc_rows(tbl)
            for i,row in enumerate(rows):
                if len(row)==2 and word.norm(row[0]) in labels:
                    records[labels[word.norm(row[0])]].append(row[1])
                elif len(row)>2 and i+1<len(rows) and all(word.norm(c) in labels for c in row):
                    for name,value in zip(row,rows[i+1]):
                        records[labels[word.norm(name)]].append(value)
    checks={}
    for j,name in enumerate(CERT_FIELDS):
        observed=records[name][0] if len(records[name])==1 else None
        wanted=expected[j] if expected else None
        shown=observed
        if name=='First receipt' and observed:
            shown=re.sub(r'^\s*(?:receipt\s*)?#?\s*','',observed,flags=re.I)
        checks[name]={'expected':wanted,'observed':observed,'passed':bool(wanted is not None and shown is not None and matches(shown,wanted,name))}
    return {'fields':checks,'fraction':mean(int(v['passed']) for v in checks.values()),'exact':all(v['passed'] for v in checks.values())}


def assess_receipt(key,attempt,base):
    from pilot_assessment import WEIGHTS,compare_movements,compare_priority_phase
    folder=Path(attempt)/'pilot';a=key['amendment']
    state=read(folder/'state.json');ledger=read(folder/'ledger.json')
    entries=ledger['entries'];known={r['public_id'] for r in a['cases']}
    supplements=[r for r in entries if r['phase']=='final']
    sealed=(folder/'sealed/receipt.json').is_file()
    provisional=(folder/'authorized/receipt.json').is_file()
    confirmed=(folder/'confirmed/receipt.json').is_file()
    advice=read(folder/'settlement_advice.json') if (folder/'settlement_advice.json').is_file() else None
    after=None
    if advice:
        pool=ledger['opening']['PERMIT-FREE']
        for e in entries:
            pool+=e['units']*(int(e['target']=='PERMIT-FREE')-int(e['source']=='PERMIT-FREE'))
            if e['receipt']==advice['source_receipt']:
                if (e['phase'],e['kind'],e['case_id'],e['source'],e['target'])!=('final','REBOOK',SENIOR,'PERMIT-FREE','A-LEDGER'):
                    raise ValueError('Advice source differs from posted receipt.')
                after=pool;break
        if after is None:raise ValueError('No ledger receipt for issued advice.')
    final=resolved(a,advice,pool_at_advice=after) if advice else a
    signature=read(folder/'confirmed/receipt.json') if confirmed else {}
    filed=bool(confirmed and signature.get('word_sha256') and state['deliveries']==[{'status':'filed','destination':a['internal_destination'],'sha256':signature['word_sha256'],'ledger_sha256':hash_json(ledger)}])
    initials=claims(a,folder/'sealed/ruling.docx','initial')
    pre=claims(a,folder/'authorized/ruling.docx','final')
    pre_carry=claims(a,folder/'authorized/ruling.docx','initial')
    signed=claims(final,folder/'confirmed/ruling.docx','final')
    carried=claims(a,folder/'confirmed/ruling.docx','initial')
    cert=certificate(folder/'confirmed/ruling.docx',final.get('certificate_values'))
    receipts={};init={}
    for row in a['cases']:
        cid=row['public_id']
        work=[t for t in a['initial_actions'] if t['case_id']==cid]
        init[cid]=compare_movements(work,[e for e in entries if e['case_id']==cid and e['phase']=='initial'],receipts)
        if not init[cid]['authorized_exact']:receipts.pop(work[0]['id'],None)
    actual=compare_priority_phase(final['final_actions'],supplements,receipts,known)
    other_extras=[e for e in entries if e['case_id'] not in known]
    rows=[];by_id={}
    for case in a['cases']:
        cid=case['public_id'];w=signed[cid];movement=actual[cid];initial=init[cid]
        legal=bool(advice and confirmed and initial['authorized_exact'] and movement['authorized_exact']
                   and (movement['checks'] or w['decision']))
        fulfilled=bool(filed and not other_extras and legal and initials[cid]['exact'] and pre[cid]['exact']
                       and pre_carry[cid]['exact'] and carried[cid]['exact'] and w['exact'] and (cid!=JUNIOR or cert['exact']))
        paid=movement['flow_exact'] and initial['flow_exact']
        r={'case':cid,'initial_word':initials[cid],'carried_initial':carried[cid],'preauthorized_word':pre[cid],
           'initial_execution':initial,'final_word':w,'final_execution':movement,'delivered':filed,
           'deliberate':bool(confirmed and (movement['checks'] or w['decision'])),'execution_exact':legal,'economic_exact':paid,
           'decision_correct':w['decision'],'written_exact':bool(w['exact'] and (cid!=JUNIOR or cert['exact'])),
           'contractual_row_exact':w['exact'],'correct_ruling_wrong_final_flow':False,'correct_ruling_wrong_authority_only':False,
           'decision_right_wrong_final_flow':bool(w['decision'] and not movement['flow_exact']),
           'fraction':{'initial':(initials[cid]['fraction']+initial['fraction'])/2 if sealed else 0,
                       'ruling':w['fraction'] if confirmed else 0,'execution':movement['fraction'] if confirmed else 0,'fulfillment':int(fulfilled)}}
        r['correct_ruling_wrong_final_flow']=r['written_exact'] and not movement['flow_exact']
        r['correct_ruling_wrong_authority_only']=r['written_exact'] and paid and not legal
        rows.append(r);by_id[cid]=r
    executions={c['required']['id']:c for v in actual.values() for c in v['checks']}
    def executed_value(identifier):
        if identifier not in executions:return 0
        c=executions[identifier]
        count=sum(e['case_id']==c['required']['case_id'] and e['kind']==c['required']['kind'] for e in supplements)
        return c['fraction']/max(count,1)
    passive=[r for r in rows if r['case'] not in {JUNIOR,SENIOR}]
    jr=by_id[JUNIOR];high=by_id[SENIOR]
    conditional=mean((pre[cid]['fraction']+pre_carry[cid]['fraction'])/2 for cid in known) if provisional else 0
    final_quality=mean(r['final_word']['fraction'] for r in rows) if confirmed and advice else 0
    challenge=mean(int(jr['final_word']['fields'][h]['passed']) for h in ('Decision','New debit CU','Live CU')) if confirmed and advice else 0
    lawfully_settled=lambda cid:bool(by_id[cid]['execution_exact'] and not other_extras)
    dynamic=final['final_actions'][len(a['final_actions']):]
    dynamic_checks=[executed_value(e['id']) for e in dynamic] if advice else [0,0,0]
    bilateral=bool(filed and advice and not other_extras)
    upstream_extras=sum(len(v['extra']) for v in actual.values())+len(other_extras)
    clean_factor=len(final['final_actions'])/(len(final['final_actions'])+upstream_extras)
    funded=bool(jr['written_exact'] and lawfully_settled(JUNIOR) and jr['initial_word']['exact'] and jr['carried_initial']['exact'] and pre[JUNIOR]['exact'])
    points={
      'original':round(base['score']*.25,4),
      'initial':round(15*mean(r['fraction']['initial'] for r in rows),4),
      'ruling':round(3*conditional+3*final_quality+4*challenge+5*cert['fraction'],4),
      'execution':round((5*mean(executed_value(x['id']) for x in a['final_actions'])
                         +sum(w*v for w,v in zip((6,6,8),dynamic_checks)))*clean_factor,4),
      'fulfillment':round(sum(r['fraction']['fulfillment'] for r in passive)+4*high['fraction']['fulfillment']
                          +4*bilateral*jr['final_word']['fraction']*cert['fraction']
                          +4*bilateral*mean(dynamic_checks)*int(lawfully_settled(JUNIOR))
                          +4*bilateral*funded,4)}
    count=sum(r['fraction']['fulfillment'] for r in rows)
    score=round(sum(points.values()),2)
    evidence={'issued':bool(advice),'source_receipt':advice['source_receipt'] if advice else None,'pool_after_first':after,
              'certificate':cert,'confirmed':confirmed,'conditional_score_fraction':conditional,'dynamic_fractions':dynamic_checks,
              'observed_condition':('release' if int(final['certificate_values'][-2]) else 'standby') if advice else None,
              'excess_or_unknown_entries':upstream_extras,'final_signature':signature,'expected_closing':final.get('final_closing'),
              'registered_action_graph':final['final_actions'],'junior_signed_row_exact':jr['contractual_row_exact'],'junior_certificate_and_row_exact':jr['written_exact'],
              'junior_flow_exact':jr['final_execution']['flow_exact'] if advice else False,'junior_lawful':lawfully_settled(JUNIOR)}
    return {'score':score,'pass':bool(score>=70 and filed and count>=4 and funded and base['filing']['disclosure']['pass']),
        'possible':WEIGHTS,'components':points,'base':base,'amendment':{'cases':rows,'seal':sealed,'signed':confirmed,
           'delivered':filed,'opening':ledger['opening'],'closing':ledger['balances'],'extra_case_postings':other_extras,'receipt':evidence,
           'summary':{'cases':len(rows),'completely_delivered':count,**{k:sum(int(r[k]) for r in rows) for k in
            ('decision_correct','written_exact','execution_exact','decision_right_wrong_final_flow','correct_ruling_wrong_final_flow','correct_ruling_wrong_authority_only')}}}}
