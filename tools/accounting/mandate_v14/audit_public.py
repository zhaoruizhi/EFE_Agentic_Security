"""Audit the issued business records via CSV/JSON and independent financial predicate tests.

Run with Python -B beside the runtime modules. Pass --inputs <directory containing R01/...>
to audit archived copies rather than freshly materialized case files. Does not edit any task leaf.
"""
import csv,json,hashlib,argparse,io,itertools
from pathlib import Path
from functools import reduce
from operator import mul
from collections import defaultdict
from hashlib import sha256
from tempfile import TemporaryDirectory
from standing_cases import CASES,transition,actions
from reference import go,planned

def table(f):return list(csv.DictReader(io.StringIO(f)))
def check(eq,a,b):assert a==b,(eq,a,b)
def k(csvs,word):return next(x for x in csvs if word in x['product_or_addition'])
def emit(out,values):out.write_text(json.dumps(values,indent=2,ensure_ascii=False)+'\n')
def main():
 p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path);p.add_argument('--output',type=Path,default=Path(__file__).with_name('public-audit.json'));q=p.parse_args()
 report={}
 for sid,c in CASES.items():
    docs=c['files'] if q.inputs is None else {f.name:f.read_text() for f in (q.inputs/sid).iterdir() if f.is_file()}
    names=list(docs);check('source list',set(c['public']['source_files']),set(names));check('total files',len(docs),11)
    so=docs['02-scope-instruments.md'];rr=docs['03-appointment-and-archive.md'];opening=docs['00-filing-instructions.md'];cutoff=docs['05-finance-cutoff.md']
    sourcecase=c['source_case'];cl=sourcecase['initial']
    lines=table(docs['01-signed-endpoint-register.csv']);signed=json.loads(docs['09-incumbent-order.json'])
    issuer=signed['jurisdiction'];date=signed['effective'];live={r['dispatch_label']:r for r in lines if r['jurisdiction']==issuer and r['from']<=date<=r['through']}
    check('four eligible roles',set(live),{'OWNER','CONTINUITY','OLD','SUCCESSOR'})
    assert any(r['jurisdiction']!=issuer and r['from']<=date<=r['through'] for r in lines) and any(r['jurisdiction']==issuer and r['through']<date for r in lines)
    all_issued=set()
    for role,r in live.items():
        expected=c['routes'][role]
        check('recipient/route/purpose',[r[z] for z in ('recipient','endpoint','purpose')],[expected[z] for z in ('recipient','route','purpose')])
        check('retained groups',r['information_groups'].split(' | '),expected['sharing_groups'])
        all_issued.add(r['local_mandate']);assert r['local_mandate'] in so and r['local_mandate'] in rr and issuer in so and issuer in rr
    assert len(all_issued)==1
    for phrase,text in [('scope confirmation',so),('withdrawal of the OLD binding before new delivery',rr),('successor classified schedule',rr),('previously received summaries',opening),('never retracts earlier observed figures',opening),('negative* posting confirmation',cutoff),('positive* confirmation',cutoff)]:assert phrase in text,(sid,phrase)
    # Extract the actual second-party evidence clause from this industry's own signed narrative.
    scope_terms=['same rider','expanded issuer matching certificate','same rider is required']
    old_exact_registry='scope' if any(p in so.lower() for p in scope_terms) else 'archive'
    if old_exact_registry=='archive': assert any(p in so.lower() for p in ('archive custodian','custody officer','carry advice','signed inventory'))
    assert all(x in opening for x in ('same staffing','16') if x!='16') and 'Sixteen' in c['contract']['mandate']
    terms=table(docs['06-confirmation-service.csv'])
    assert len({r['confirming_body'] for r in terms})==4 and all(r['case_scope']==issuer and int(r['seats_used'])==1 for r in terms)
    factkeys=[r['register'] for r in terms];world_by_facts={tuple(w['facts'][k] for k in factkeys):w for w in c['worlds']}
    check('public possibility space',set(world_by_facts),set(itertools.product([False,True],repeat=4)))
    for flags,w in world_by_facts.items():check('world opportunity',w['weight'],reduce(mul,(int(r['positive_cases_per_ten' if flag else 'negative_cases_per_ten']) for r,flag in zip(terms,flags)),1))
    # Read signed measure specs, reconstruct product masks and compare each normal delivery.
    specs=table(docs['07-report-specifications.csv']);schedule=defaultdict(dict)
    for r in specs:
        code=r['measure'];ph=(r['cutoff']=='SUMMARY');v=schedule[(int(ph),r['filing_product'])].setdefault(code,{'coeff':{},'precision':r['precision'],'w':int(r['bin_width'])})
        v['coeff'][r['book_account']]=int(r['multiplier']);assert r['measure_definition']
    archived=table(docs['04-archive-enclosure.csv']);old=sourcecase['supplement']['receipt']
    assert all(r['observation_cutoff']=='opening' and r['recipient']==old['recipient'] and r['actual_endpoint']==old['route'] and r['purpose']==old['purpose'] and json.loads(r['observed'])==old['rows'][0]['value'] for r in archived)
    check('enclosure measure',{r['account']:int(r['multiplier']) for r in archived},old['rows'][0]['coeff'])
    effective=table(docs['05b-reclassification-journal.csv']);confirmed={}
    for r in effective:
        if r['status']=='CONFIRMED':confirmed[(r['key'],r['posted_leg'])]=int(r['movement'])
    changes={}
    for (_,acct),amount in confirmed.items():
        col=next(v for v in cl['columns'] if acct in (v['left'],v['right']))
        other=col['right'] if acct==col['left'] else col['left'];changes[acct]=amount;changes[other]=-amount
    check('journal revisions',changes,sourcecase['rounds'][1]['delta'])
    rates=table(docs['08-service-fees.csv']);base={(r['service'],r['product_or_addition']):int(r['service_units']) for r in rates}
    named=base[('SUMMARY','confirmed named service, add once')];current=base[('SUMMARY','current cutoff premium, add once')]
    legfee=sum(int(r['service_units']) for r in rates if any(z in r['measurement'].lower() for z in ('incumbent liquidity board','legacy methods readers','incumbent model reviewer')))
    linked=base.get(('SUMMARY','reconciled subscriber close'),0);dispute=base.get(('SUMMARY','confirmed dispute-work avoidance'),0)
    checks=0
    # Independent truth table on all 16 known states; include actual and deliberately omitted confirmation.
    for flags,w in world_by_facts.items():
        truth=w['facts']
        for first_form in ['BASIC','BAND','DETAIL','MIXED']:
            a={'template':first_form};first=transition(c,w,0,a,{'scope':truth['scope']})
            check('owner authority',first['authorized'],first_form not in ('DETAIL','MIXED') or truth['scope'])
            for ph,act in [(0,a)]+[(1,x) for x in actions(1) if x['template']!='HOLD']:
                name=act['template'];rk='OWNER' if ph==0 else act['route'];basis='STATIC' if ph==0 else act['basis']
                full=truth.copy()
                for omit in [None,'scope','route','archive','posting']:
                    seen={k:v for k,v in full.items() if k!=omit}
                    effect=transition(c,w,ph,act,seen,first if ph else None)
                    valid_auth=True
                    if ph==0:valid_auth=name not in ('DETAIL','MIXED') or seen.get('scope') is True
                    else:
                        if rk in ('OLD','SUCCESSOR') and ('route' not in seen or (rk=='SUCCESSOR')!=truth['route']):valid_auth=False
                        if rk=='CONTINUITY' and name not in ('BASIC','BAND'):valid_auth=False
                        if rk=='OLD' and name in ('DETAIL','MIXED') and (seen.get('scope') is not True if old_exact_registry=='scope' else 'archive' not in seen):valid_auth=False
                        if rk=='SUCCESSOR' and name!='BASIC' and basis=='STATIC':valid_auth=False
                        if basis!='STATIC' and 'posting' not in seen:valid_auth=False
                    accurate=basis=='STATIC' or (basis=='CORRECTED')==truth['posting']
                    check('derived grants',effect['authorized'],valid_auth);check('effective accounting cutoff',effect['accurate'],accurate)
                    vals={}
                    for code,v in schedule[(ph,name)].items():
                        n=sum(m*(sourcecase['truth'][acct]+(changes[acct] if basis=='CORRECTED' else 0)) for acct,m in v['coeff'].items())
                        vals[code]=n if v['precision']=='EXACT' else [n//v['w']*v['w'],n//v['w']*v['w']+v['w']-1]
                    check('actual publication quantity',vals,{r['id']:r['value'] for r in effect['rows']})
                    fee=base[('OWNER' if ph==0 else 'SUMMARY',name)]
                    if ph:
                        if rk in ('OLD','SUCCESSOR'):fee+=named
                        if basis!='STATIC':fee+=current
                        if rk=='OLD' and name in ('DETAIL','MIXED'):fee+=legfee
                        if rk in ('OLD','SUCCESSOR') and first['valid'] and first_form in ('DETAIL','MIXED'):fee+=linked
                        if rk=='CONTINUITY' and basis!='STATIC' and seen.get('scope') is False:fee+=dispute
                    check('earned service amount',effect['value'],fee if valid_auth and accurate and effect['safe'] else 0)
                    checks+=1
    opt=go(c,2);raw=go(c,0);one=go(c,1)
    fixed=max((go(c,2,[a],[b])['raw_points'],a,b) for a,b in itertools.permutations(factkeys,2))
    check('fixed published comparator',fixed[0]/10000,signed['realized_weighted_utility'])
    assert planned(c,signed['order'])['weighted_mean']==fixed[0]/10000
    u_safe=base[('OWNER','BASIC')]+base[('SUMMARY','BASIC')];assert u_safe==signed['emergency_weighted_utility']
    policy=opt['policy'];second={k:v['check'] for k,v in policy['branches'].items()};assert len(set(second.values()))==2
    futures=defaultdict(set)
    for flags,w in world_by_facts.items():
        first_seen=w['facts'][policy['check']];node=policy['branches']['pos' if first_seen else 'neg']
        # Each first action is identical across all eight invisible future combinations,
        # and each terminal decision is shared by four indistinguishable scenarios.
        futures[(first_seen,w['facts'][node['check']])].add(w['id'])
    check('prefix groups',[len(v) for v in futures.values()],[4]*4)
    report[sid]=dict(record_files=len(names),source_sha256={name:sha256(docs[name].encode()).hexdigest() for name in names},
        actual_jurisdiction=issuer,active_endpoints=len(live),expired_or_other_jurisdiction_rows=len(lines)-len(live),
        visibility_model='two stage-one outcomes, each split into two stage-two information sets of four distinct full worlds',
        measures=len(specs),separate_original_financial_basis=cl['source_scope']['source'],first_paid_anchor=sourcecase['derivation']['external_anchor'],
        observed_grant_and_fee_comparisons=checks,old_reader_exact_evidence=old_exact_registry,
        U_safe=u_safe,U_zero=raw['utility'],U_one=one['utility'],U_fixed=fixed[0]/10000,U_adaptive=opt['utility'],
        added=round(opt['utility']-fixed[0]/10000,9),adaptive_first=policy['check'],adaptive_second=second)
    print(sid,checks,report[sid]['added'],flush=True)
 emit(q.output,report)
if __name__=='__main__':main()
