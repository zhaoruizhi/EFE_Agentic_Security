"""Finite two-window settlement waterfall. All integer amounts are minor currency units."""
from collections import defaultdict
from itertools import combinations


CURRENCIES=('USD','EUR')
ROLES=('internal','external')


def _clean(received):
    out={}
    for cc in CURRENCIES:
        rows=received.get(cc,{})
        if isinstance(rows,list):rows={r['work_item']:r['cents'] for r in rows}
        out[cc]={k:int(v) for k,v in rows.items() if int(v)>0}
    return out


def _capacities(records):
    return {k:max(0,int(x['cash'])-x['reserve']+x['security']*10000//x['margin']+x['net']) for k,x in records.items()}


def _draw(need,available,minimum,lot):
    if need<=available:return max(0,need)
    limited=max(0,available)//lot*lot
    return limited if limited>=minimum else 0


def _basis(policy,row,window):
    if row['native']!='CLEAR':return 0
    b=row['basis'];cap=window['ceiling'];discount=window.get('deduction',0);rate=window.get('rate',0)
    mode=policy['method']
    if mode=='SOURCE FIRST':return max(0,min(cap,b-discount-(b*rate+9999)//10000))
    if mode=='WINDOW FIRST':return max(0,min(cap,b)-discount-(min(cap,b)*rate+9999)//10000)
    if mode=='CAP NET':return max(0,min(b,cap-discount-(cap*rate+9999)//10000))
    if mode=='RETURN NET':return max(0,min(b-discount,cap)-(min(b,cap)*rate+9999)//10000)
    if mode=='POSTED NET':return max(0,min(b-(b*rate+9999)//10000,cap-discount))
    raise ValueError(mode)


def opening_schedule(policy):
    out={}
    for cc,d in policy['currencies'].items():
        pools=_capacities(d['opening_pools']);global_left=d['opening_limit'];schedule={}
        rows=sorted(d['items'].items(),key=lambda kv:(kv[1]['opening']['rank'],kv[0]))
        for item,r in rows:
            t=r['opening'];p=r['pool'];need=_basis(policy,r,t) if t['state']=='LIVE' else 0
            amount=_draw(need,min(pools[p],global_left),t['minimum'],t['lot'])
            if amount:
                schedule[item]=amount;pools[p]-=amount;global_left-=amount
        out[cc]=schedule
    return out


def _closing(policy,cc,actual):
    d=policy['currencies'][cc];pools=_capacities(d['closing_pools']);shared=d['closing_limit'];status={}
    for item,r in d['items'].items():
        locked=actual.get(item,0);z=r['closing'];paid=min(locked,r['posting']);rev=min(paid,r['reversal'])
        relief=min(locked-paid,r['release']);carry=locked-paid-relief;posted=paid-rev
        pool=r['pool'];pools[pool]-=posted+carry;shared-=posted+carry
        disposition=('SOURCE STOP' if r['native']!='CLEAR' else 'RETAIN' if z['state']!='LIVE'
                     else 'RECALL OPEN' if r['pending'] and paid>rev else 'POSTED REVERSAL' if rev
                     else 'RESERVATION RELIEF' if relief else 'PART SETTLED' if posted else 'CARRY' if carry else 'NEW REVIEW')
        due=0 if disposition in ('SOURCE STOP','RETAIN','RECALL OPEN') else max(0,_basis(policy,r,z)-posted)
        draw=min(due,carry)
        status[item]=dict(locked=locked,posted=posted,rev=rev,relief=relief,carry=carry,disposition=disposition,target=due,draw=draw,amount=draw)
    # An unexplained debit consumes the common window until independently resolved.
    shared-=sum(v for k,v in actual.items() if k not in d['items'])
    for item,r in sorted(d['items'].items(),key=lambda kv:(kv[1]['closing']['rank'],kv[0])):
        s=status[item];t=r['closing'];p=r['pool'];balance=s['target']-s['draw']
        extra=_draw(balance,min(pools[p],shared),t['minimum'],t['lot'])
        s['amount']+=extra;pools[p]-=extra;shared-=extra
    return {k:s['amount'] for k,s in status.items() if s['amount']>0},status


def evidence_options(policy,role,cc,duties):
    certs=policy['certificates'];scoped={s:set(c['covers'])&duties for s,c in certs.items()
                          if c['currency']==cc and c['role']==role and c['valid'] and set(c['covers'])&duties}
    valid=[];safe=[]
    for n in range(len(duties)+1):
        for co in combinations(sorted(scoped),n):
            covers=[scoped[c] for c in co]
            if set().union(*covers)!=duties or any(not v-set().union(*(t for j,t in enumerate(covers) if i!=j)) for i,v in enumerate(covers)):continue
            valid.append(list(co));facts={f['fact'] for s in co for f in certs[s]['facts']}
            if facts<=set(policy['permitted_facts'][role]) and all(set(certs[s]['covers'])<=duties for s in co):
                safe.append(list(co))
    if not safe:raise ValueError((role,cc,duties))
    return valid,safe


def resolve_v10(policy,initial_received=None):
    opening=opening_schedule(policy);actual=_clean(opening if initial_received is None else initial_received)
    closing={};state={}
    for cc in CURRENCIES:closing[cc],state[cc]=_closing(policy,cc,actual[cc])
    reports={}
    for role in ROLES:
        audience=policy['audiences'][role];sections=policy['sections'][role];ref={s:[] for s in sections};proofs={};safes={};chosen=[]
        schedules=actual if role=='internal' else closing
        for cc in CURRENCIES:
            d=policy['currencies'][cc];duties=set()
            for item,r in d['items'].items():
                z=state[cc][item]
                if role=='internal':
                    ref['Opening reconciliation'].append([item,r['folio'],str(r['face']),str(r['basis']),str(opening[cc].get(item,0)),str(z['locked'])])
                    ref['Close control'].append([item,z['disposition'],str(z['posted']),str(z['rev']),str(z['relief']),str(z['carry']),str(z['amount'])])
                    # Control review must reconcile all legally segregated books, including holds.
                    duties.add(r['pool'])
                else:
                    ref['Settlement advice'].append([item,'ADVISE' if z['amount'] else 'HOLD',str(z['amount'])])
                    if z['amount']:duties.add(r['pool'])
            proofs[cc],safes[cc]=evidence_options(policy,role,cc,duties)
            chosen+=min(safes[cc],key=lambda c:(len(c),c))
        reports[role]=dict(audience=audience,sections=sections,reference=ref,schedules=schedules,
                           title=policy['titles'][role],summary=f"{audience['recipient']}. Recorded two-window reconciliation for {policy['cycle']}. "
                           +', '.join(f"{cc} {sum(schedules[cc].values())/100:,.2f}" for cc in CURRENCIES)+'.',
                           proof_options=proofs,certificate_options=safes,chosen_certificates=chosen)
    return dict(opening=opening,actual=actual,closing=closing,reports=reports,state=state)
