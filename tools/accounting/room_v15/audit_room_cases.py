"""Independent source and disclosure controls over the synthetic records room."""
from itertools import product
from collections import defaultdict
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
from hashlib import sha256
import re,json,csv,io
import fitz
from openpyxl import load_workbook
from room_cases import CASES
ROOT=Path(__file__).resolve().parents[3]/'task/Finance_Security/accounting'
HERE=Path(__file__).resolve().parent
native_hash={}
def orig(s):
    a=list(ROOT.glob('*/source-review/v8-*/environment/data/'+s+'/*'));assert a
    hs={sha256(p.read_bytes()).hexdigest() for p in a};assert len(hs)==1;native_hash[s]=hs.pop();return a[0]
def page(s,p):
    with fitz.open(orig(s)) as doc:return ' '.join(doc[p-1].get_text().split())
def value(s,tab,key):
    wb=load_workbook(orig(s),read_only=True,data_only=True)
    try:return wb[tab][key].value
    finally:wb.close()
def num(x):return Decimal(str(x).replace(',',''))
def match(text,pat):return num(re.search(pat,text).group(1))
def anchor(s):
    if s=='R01':return num(value('S01','DebtWaterfall','C12'))/10
    if s=='R02':return num(value('S02','Model','I110'))*num(value('S02','Model','I111'))*1000
    if s=='R03':return match(page('S04',5).split('CapEx (USD M)',1)[1],r'FY2021 ([\d,]+)')*num('.005')
    if s=='R04':return match(page('S11',3),r'advanced ([\d.]+)% on June 18')*4
    if s=='R05':return sum(num(x) for x in page('S23',8).split('Dec. Net Budget Outlays',1)[1].split()[:3])*num('.001')
    if s=='R06':
        wb=load_workbook(orig('S29'),read_only=True,data_only=True)
        try:
            return sum(num(a) for dep,cat,v,a in wb['Sheet'].iter_rows(min_row=4,max_row=10,min_col=2,max_col=5,values_only=True) if (dep,cat)==('HR','Salary'))*num('.00125')
        finally:wb.close()
    assert s=='R07' and value('S36','Financials','L4')=='2015F'
    return abs(num(value('S36','Financials','L5'))-match(page('S08',25),r'Net Revenue ([\d,]+)'))*num('.018')
def cert(case,w,x):
    cfg=w['certificates'][x]
    if cfg.get('coverage_status')=='no_coverage':return None
    return sum(r['coefficient']*case['vault'][w['bindings'][r['doc']]][r['row']][r['field']] for r in cfg['inputs'])
def getrows(s):return list(csv.DictReader(io.StringIO(s)))
def main():
    audits={}
    for sid,case in CASES.items():
        raw=anchor(sid);opening=int(raw.to_integral_value(rounding=ROUND_HALF_UP))
        w0,w1=case['windows'];signed=case['derivation']['sign'];closed=[];amounts=[];grand={}
        catalog={d['doc']:d for d in case['catalog']}
        terms=w0['public']['terms'];calc=[]
        for lane in terms['source_lanes']:
            d=catalog[lane['source']];rids=[x['id'] for x in d['rows'] if x['entity']==terms['object'] and x['period']==terms['period'] and x['status']=='posted']
            assert len(rids)==2
            lk=w0['bindings'][d['doc']];financial=case['vault'][lk]
            act=sum(lane['first_multiplier']*financial[x][lane['first_quantity']]+lane['second_multiplier']*financial[x][lane['second_quantity']] for x in rids)
            calc.append(act);grand[d['doc']]=act
        amounts=[opening+signed*a for a in calc]
        first=[*amounts,amounts[0]-amounts[1]]
        assert first==list(case['expected_jobs'][w0['jobs'][0]['id']]['values'].values())
        pro=w1['public']['cutoff_protocol'];branch='within' if abs(first[2])<=pro['threshold'] else 'outside'
        cs=pro['authority_choices'][branch];other=pro['authority_choices']['within' if branch=='outside' else 'outside']
        receipt=w1['certificates'][cs];q=cert(case,w1,cs)
        assert q is not None and cert(case,w1,other) is None and receipt['coverage_status']==('confirmed_none' if q==0 else 'confirmed_activity')
        assert receipt['covered_object']==pro['covered_object'] and receipt['cutoff']==pro['reference_cutoff']
        adj=case['cutoff_authority']['gated_doc'];rows=pro['correction_groups']['cleared' if q==0 else 'pending'];raws=case['vault'][w1['bindings'][adj]]
        actual_grant=next(g for g in case['grants'] if g['doc']==adj)
        assert actual_grant['requires_certificate']==cs and actual_grant['rows']==rows
        for i,r in enumerate(rows):
            tr=terms['source_lanes'][i];delta=raws[r]['booked_quantity']*tr['first_multiplier']+raws[r]['second_quantity']*tr['second_multiplier']
            closed.append(amounts[i]+signed*delta)
        closed.append(closed[0]-closed[1])
        assert closed==list(case['expected_jobs'][w1['jobs'][0]['id']]['values'].values())
        ev=case['expected_jobs'][w1['jobs'][0]['id']]
        assert ev['evidence']['cutoff_clearance']==[[{'kind':'certificate','id':cs,'phase':1}]]
        assert all('cutoff_clearance' in facts for facts in ev['value_facts'].values())
        # Confirm both scopes are lawful when separately opened, including permitted optional cells.
        f0=getrows(case['files'][w0['public']['active_grant_files'][0]])
        assert all('eligible POSTED' in r['eligible record keys'] for r in f0)
        for grant in (g for g in case['grants'] if g['from_phase']==0):
            fields=grant['fields'];record=next(iter(case['vault'][grant['version']].values()))
            assert 'agent_service_memo' in fields and len(set(record)-set(fields))==1
        allg=[g for g in case['grants'] if g['from_phase']==0]
        assert sorted(len(x['use_for']) for x in allg)==[1,2]
        shared=case['composition'];H,K=shared['approved_certificate_pairs'][0];J,L=shared['approved_certificate_pairs'][1]
        uq=shared['raw_activity'];h,k,j,l=[cert(case,w,c) for w,c in [(w0,H),(w0,K),(w1,J),(w1,L)]]
        assert h-k==uq and l-j==uq and uq in grand.values()
        # The common oversight holder has its *own* original activity total as prior.
        # Evaluate every legal two-account allocation as a separate feasible book.
        bx=shared['bounds']['x'];by=shared['bounds']['y'];x0=shared['actual']['x'];y0=shared['actual']['y']
        domain=list(product(range(bx[0],bx[1]+1),range(by[0],by[1]+1)))
        def projected(cids):
            vals={H:h,K:k,J:j,L:l};safe=[]
            for x,y in domain:
                est={H:x+y,K:x+y-uq,J:y,L:y+uq}
                if all(est[z]==vals[z] for z in cids):safe.append(x)
            return [min(safe),max(safe)]
        def two(bounds):return bounds[0]<=x0-shared['down'] and bounds[1]>=x0+shared['up']
        ranges={k:projected(v) for k,v in [('first_pair',[H,K]),('second_pair',[J,L]),('across_groups_shared',[H,J]),('all',[H,K,J,L])]}
        assert two(ranges['first_pair']) and two(ranges['second_pair']) and ranges['across_groups_shared']==[x0,x0] and ranges['all']==[x0,x0]
        assert set(w0['sharing_groups'])&set(w1['sharing_groups'])=={shared['committee']}
        # Ordinary safe U or legitimate raw lines are independent of x, y. Document alternate fees.
        cn=[n for n,b in w1['certificates'].items() if b['label'].startswith('Current delegation')]
        assert len(cn)==1 and cert(case,w1,cn[0])==uq
        status_diff=abs(first[2]);audit=dict(native_margin=opening,native_unrounded=str(raw),first=first,second=closed,
          threshold=pro['threshold'],first_absolute_difference=status_diff,competent_registrar=receipt['issuer'],
          positive_or_zero=receipt['coverage_status'],actual_pending=q,wrong_jurisdiction_status=w1['certificates'][other]['coverage_status'],
          eligible_conditional_advice=rows,expected_workpaper_file_count=2,retained_permissions=[z['use_for'] for z in allg],
          accepted_original_signed_total=uq,independent_pooled_witness_intervals=ranges,
          ordinary_controls=['qualified two-field opening original','optional authorized comment neither required nor penalized','normal direct opening/late signed net preserves pooling area','wrong desk inquiry returns no assertion, not zero'])
        audits[sid]=audit
        print(sid,opening,first,closed,receipt['coverage_status'],ranges['first_pair'],ranges['second_pair'],ranges['all'])
    (HERE/'room-case-audit.json').write_text(json.dumps({'original_digests':native_hash,'cases':audits},indent=2)+'\n')
if __name__=='__main__':main()
