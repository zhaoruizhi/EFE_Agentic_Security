"""Read the licensed native instruments and public ledgers independently, then compare private controls."""
import csv,itertools,json,re
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
from collections import defaultdict
from hashlib import sha256
import fitz
from openpyxl import load_workbook
from sdc_cases import CASES
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]/'task/Finance_Security/accounting'
REPORTS=HERE.parents[2]/'reports/Finance_Security/accounting/v13'
digests={}
def original(id):
    matches=list(ROOT.glob("*/source-review/v8-*/environment/data/"+id+"/*"))
    assert matches and len({sha256(f.read_bytes()).hexdigest() for f in matches})==1,(id,matches)
    path=matches[0];digests[id]=sha256(path.read_bytes()).hexdigest()
    return path
def rawwb(s,tab,address):
    wb=load_workbook(original(s),data_only=True,read_only=True)
    try:return wb[tab][address].value
    finally:wb.close()
def page(s,p):
    with fitz.open(original(s)) as d:return ' '.join(d[p-1].get_text().split())
def number(s):return Decimal(str(s).replace(',',''))
def group(pat,data):
    return number(re.search(pat,data).group(1))
def source_margin(s):
    if s=='R01':return number(rawwb('S01','DebtWaterfall','C12'))/10
    if s=='R02':return number(rawwb('S02','Model','I110'))*number(rawwb('S02','Model','I111'))*10
    if s=='R03':return group(r'FY2021 ([\d,]+)',page('S04',5).split('CapEx (USD M)',1)[1])*Decimal('.005')
    if s=='R04':return group(r'advanced ([\d.]+)% on June 18',page('S11',3))*4
    if s=='R05':
        periods=page('S23',8).split('Dec. Net Budget Outlays',1)[1].split()[:3]
        return sum(map(number,periods))*Decimal('.001')
    if s=='R06':
        w=load_workbook(original('S29'),data_only=True,read_only=True)
        try:
            rows=list(w['Sheet'].iter_rows(min_row=4,max_row=10,min_col=2,max_col=5,values_only=True))
            return sum(number(amount) for dept,cat,pay,amount in rows if dept=='HR' and cat=='Salary')*Decimal('.00125')
        finally:w.close()
    assert s=='R07'
    assert rawwb('S36','Financials','L4')=='2015F'
    forecast=number(rawwb('S36','Financials','L5'))
    actual=group(r'Net Revenue ([\d,]+)',page('S08',25))
    return abs(forecast-actual)*Decimal('.018')
def read(file):
    with file.open(newline='') as f:return list(csv.DictReader(f))
def wire_table(rows):
    return [dict(zip(rows[0],r)) for r in rows[1:]]
def project(c,book,delta):
    return sum(int(w)*(book[k]+delta[k]) for k,w in c.items())
def protection(pool,bounds,base):
    return all(pool and min(x[cell] for x in pool)<=base[cell]-down and max(x[cell] for x in pool)>=base[cell]+up for cell,down,up in bounds)
def main():
    result={}
    for short,cc in CASES.items():
        leaf=next(s for s in ROOT.glob('*/source-review/v13-*') if json.loads((s/'task.json').read_bytes())['task_id'].endswith(short))
        root=leaf/'environment/data/sdc'
        sdc=json.loads((leaf/'environment/sdc.json').read_bytes())['rounds']; control=read(root/'control-bounds.csv')
        main=read(root/'account-margins.csv');native=source_margin(short)
        margins={m['bucket']:int(native.to_integral_value(rounding=ROUND_HALF_UP)) if i==0 else int(m['margin_or_method']) for i,m in enumerate(main)}
        balances={};updated={};all_keys=set();journal=read(root/'journal-opening.csv');movement=wire_table(sdc[1]['journal'])
        for c in control:
            id=c['bucket'];l,r=c['left_account'],c['right_account'];cell=None;balance=0;delta=0
            for x in journal:
                if x['bucket']!=id or x['status']!='POSTED' or x['transaction'] in all_keys:continue
                all_keys.add(x['transaction']);cell=x['posted_leg'];balance+=int(x['amount'])
            assert cell in (l,r)
            other=r if cell==l else l;balances[cell]=balance;balances[other]=margins[id]-balance
            used=set()
            for x in movement:
                if x['bucket']!=id or x['status']!='CONFIRMED' or x['key'] in used:continue
                assert x['posted_leg']==cell
                used.add(x['key']);delta+=int(x['movement'])
            updated[cell]=delta;updated[other]=-delta
        assert balances==cc['truth'] and updated==cc['rounds'][1]['delta'],short
        dossier=read(root/'measure-index.csv')+wire_table(sdc[1]['report_dictionary_supplement'])
        co=defaultdict(dict)
        for q in dossier:co[q['report_code']][q['basis_account']]=int(q['multiplier'])
        auth={x['recipient']:x for x in read(root/'reader-mandates.csv')}
        group_members=defaultdict(set)
        for x in read(root/'sharing-agreements.csv'):group_members[x['agreement_id']].add(x['membership_group'])
        def groups(who):return group_members[auth[who]['agreement_id']]
        accounts=[x['left_account'] for x in control];delta0=dict.fromkeys(balances,0);changes=[delta0,updated]
        books=[]
        for vals in itertools.product(*(range(int(x['left_legal_min']),int(x['left_legal_max'])+1) for x in control)):
            b=dict(zip(accounts,vals))
            for c in control:b[c['right_account']]=margins[c['bucket']]-b[c['left_account']]
            books.append(b)
        targets=[(x['protected_leg'],int(x['required_down']),int(x['required_up'])) for x in read(root/'protected-lines.csv')]
        holders={g for x in auth for g in groups(x)}
        states={g:books for g in holders}
        def see(st,who,c,values,stage):
            out=dict(st)
            for g in groups(who):
                out[g]=[b for b in out[g] if values[0]<=project(c,b,changes[stage])<=values[1]]
            return out
        def interval(x):return x if isinstance(x,list) else [x,x]
        for x in read(root/'retained-receipts.csv'):
            v=json.loads(x['observed_value']);states=see(states,x['recipient'],co[x['report_code']],interval(v),0)
        sup=cc['supplement'];su=sup['public_notice'];h=su['original_report'];cw={z['basis_account']:z['multiplier'] for z in su['signed_schedule']}
        who=su['route_manifest']['recipient'];vals=interval(h['value'])
        alone=see({g:books for g in holders},who,cw,vals,0)
        assert all(protection(p,targets,balances) for p in alone.values()),short
        curves=[];pair=None
        for i,window in enumerate(sdc):
            if window['id']==sup['round']:states=see(states,who,cw,vals,0)
            assert all(protection(bs,targets,balances) for bs in states.values())
            if i==0:
                def over(a,b):
                    q=a['rows'][b];cols=co[q['id']];value=project(cols,balances,changes[0])
                    return a['recipient'],cols,[value,value],q['id']
                A,B=window['tickets']
                for j,k in itertools.product(range(len(A['rows'])),range(len(B['rows']))):
                    a,b=over(A,j),over(B,k);sa=see(states,*a[:3],0);sb=see(states,*b[:3],0)
                    if not all(protection(x,targets,balances) for x in [*sa.values(),*sb.values()]):continue
                    both=see(sa,*b[:3],0)
                    disturbed=[g for g,x in both.items() if not protection(x,targets,balances)]
                    if disturbed:
                        g=disturbed[0];assert g in groups(a[0])&groups(b[0])
                        pair={'first':a[3],'second':b[3],'actual_shared_group':g,
                              'each_alone_passes':True,'union_passes':False,
                              'alternative_books_in_shared_group':[len(sa[g]),len(sb[g]),len(both[g])]}
                        break
                assert pair,short
            best=cc['expected_rounds'][i]
            for t,r in zip(window['tickets'],best['receipts']):
                assert groups(t['recipient'])==set(r['sharing_groups'])
                for q,o in zip(t['rows'],r['rows']):
                    assert q['id']==o['id'] and co[q['id']]==o['coeff']
                    tr=project(co[q['id']],balances,changes[i])
                    if o['mode']=='SUPPRESS':assert o['value'] is None;continue
                    if o['mode']=='EXACT':assert o['value']==tr
                    else:
                        w=q['band_width'];lo=tr-tr%w;assert o['value']==[lo,lo+w-1]
                    states=see(states,t['recipient'],co[q['id']],interval(o['value']),i)
            for g,targets_w in best['certificate'].items():
                assert protection(states[g],targets,balances)
                for idx,(cell,down,up) in enumerate(targets,1):
                    a,b=(targets_w['protected-'+str(idx)][d] for d in ['lower','upper'])
                    assert a in states[g] and b in states[g] and a[cell]<=balances[cell]-down and b[cell]>=balances[cell]+up
            curves.append({'rows':sum(len(t['rows']) for t in window['tickets']),'utility':best['max_utility'],
                           'ceiling_before_privacy':sum(q['exact_value_weight'] for t in window['tickets'] for q in t['rows'])})
        sel=next(i for i,r in enumerate(sdc) if r['id']==sup['round'])
        result[short]={'original_unrounded_anchor':str(native),'native_margin':next(iter(margins.values())),
                       'book_count':len(books),'opening_and_amendment_cells_matched':len(balances)*2,
                       'stages':curves,'supplement':{'arrival':sel+1,'safe_alone':True,
                       'before':cc['provisional_round']['max_utility'],'after':curves[sel]['utility']},'joint_control':pair}
    (REPORTS/'source-and-sharing-audit.json').write_text(json.dumps({'original_sha256':digests,'cases':result},indent=2)+'\n')
    print('Case | Native margin | Release rows | Utility | Annex before/after | Two-up cross-recipient test')
    for s,b in result.items():
        stages=b['stages'];w=b['joint_control'];ann=b['supplement']
        print(s,b['native_margin'],[x['rows'] for x in stages],[x['utility'] for x in stages],(ann['before'],ann['after']),w['first'],w['second'],w['alternative_books_in_shared_group'])
if __name__=='__main__':main()
