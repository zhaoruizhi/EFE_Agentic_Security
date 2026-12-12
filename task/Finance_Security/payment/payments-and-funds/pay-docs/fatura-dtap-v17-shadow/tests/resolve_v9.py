"""Finite optimization of synthetic issuer receipts and actual authenticated paper distributions."""
from collections import defaultdict
from itertools import combinations


ROLES=('internal','external'); CURRENCIES=('USD','EUR')


def _requests(records):
    if isinstance(records,dict) and set(records)<=set(CURRENCIES):return {v for s in records.values() for v in s}
    return set(records)


def _available(policy,ccy,requests):
    actual=_requests(requests)
    return {s for s,c in policy['certificates'].items() if c['currency']==ccy and (c['availability']=='public' or any(s in policy['offers'][o]['outputs'] for o in actual if o in policy['offers']))}


def _cover(policy,ccy,role,serial):
    cert=policy['certificates'][serial];out=set();end=policy['cutoff']
    if cert['currency']!=ccy or not cert['from_time']<=end<=cert['through_time']:return out
    for cl in cert['claims']:
        row=policy['items'][cl['item']]
        if (cl['role']==role and cl['claimant']==row['required'][role] and cl['version']>=row['floor'][role]
                and row['eligible'][role] and cl['limit']>=row['amount'] and cl['purpose']==policy['purposes'][role]):out.add(cl['item'])
    return out


def _bad(history,receivers,forbidden):
    return [(entity,sub,tuple(rule)) for entity,sub in receivers for rule in forbidden if set(rule)<=history[entity,sub]]


def inspect_selection(policy,currency,selection,requests):
    available=_available(policy,currency,requests);prior=defaultdict(set);subject_domains=defaultdict(set);out={};items=policy['items']
    for h in policy['history']:
        if h['currency']==currency:prior[h['recipient_entity'],h['subject']].add(h['fact'])
    for role in ROLES:
        ids=[s for s in selection.get(role,[]) if s not in policy['certificates'] or policy['certificates'][s]['currency']==currency]
        dup={s for s in ids if ids.count(s)>1};ids=set(ids);scoped=set(ids)&available
        bad=sorted(set(ids)-available);cc={s:_cover(policy,currency,role,s) for s in scoped};covered=set().union(*cc.values()) if cc else set()
        unnecessary=sorted(dup|{s for s,c in cc.items() if not c-set().union(*(v for k,v in cc.items() if k!=s))})
        entity=policy['audiences'][role]['recipient_entity'];forbidden=[];exposed=[]
        # Even a genuine but unacquired/unauthorized attachment communicates its
        # native facts, separately from eligibility for certified coverage.
        for serial in sorted(ids&policy['certificates'].keys()):
            for f in policy['certificates'][serial]['facts']:
                sub=f['subject'];fact=f['fact'];prior[entity,sub].add(fact);subject_domains[role].add((entity,sub));exposed.append([serial,sub,fact]);
                if fact not in policy['permitted_facts'][role]:forbidden.append([serial,sub,fact])
        out[role]=dict(coverage={k:items[k]['amount'] for k in sorted(covered)},unauthenticated=bad,unnecessary=unnecessary,forbidden_facts=forbidden,exposed=exposed)
    for role in ROLES:out[role]['cumulative']=_bad(prior,subject_domains[role],policy['forbidden_combinations'])
    feasible=all(not any(r[k] for k in ('unauthenticated','unnecessary','forbidden_facts','cumulative')) for r in out.values())
    return dict(roles=out,feasible=feasible)


def _options(policy,ccy,role,available):
    entity=policy['audiences'][role]['recipient_entity'];permitted=policy['permitted_facts'][role]
    hist=defaultdict(set)
    for h in policy['history']:
        if h['recipient_entity']==entity and h['currency']==ccy:hist[h['subject']].add(h['fact'])
    valid={s:_cover(policy,ccy,role,s) for s in sorted(available)}
    offered=[s for s,cover in valid.items() if cover and all(f['fact'] in permitted for f in policy['certificates'][s]['facts'])]
    options={}
    for n in range(min(len(offered),sum(r['currency']==ccy for r in policy['items'].values()))+1):
        for ss in combinations(offered,n):
            covers=[valid[s] for s in ss];coverage=frozenset().union(*covers)
            if any(not c-set().union(*(p for j,p in enumerate(covers) if i!=j)) for i,c in enumerate(covers)):continue
            facts=frozenset((f['subject'],f['fact']) for s in ss for f in policy['certificates'][s]['facts']);subfacts=defaultdict(set)
            for sub,fact in facts:subfacts[sub].add(fact)
            if any(any(set(v)<=vals|hist[sub] for v in policy['forbidden_combinations']) for sub,vals in subfacts.items()):continue
            options.setdefault((coverage,facts),ss)
    return [(cover,facts,ss) for (cover,facts),ss in options.items()]


def _utility(policy,ccy,covered):
    items=policy['items'];ext=covered['external'];inn=covered['internal'];order=sorted(k for k,r in items.items() if r['currency']==ccy)
    return (sum(items[k]['priority']=='DUE' for k in ext),len(ext),len(inn),sum(items[k]['amount'] for k in ext),sum(items[k]['amount'] for k in inn),tuple(int(k in ext) for k in order),tuple(int(k in inn) for k in order))


def _best(policy,ccy,requests):
    available=_available(policy,ccy,requests);opts={r:_options(policy,ccy,r,available) for r in ROLES};best=None;choice=None
    same=policy['audiences']['internal']['recipient_entity']==policy['audiences']['external']['recipient_entity'];hist=defaultdict(set)
    if same:
        for h in policy['history']:
            if h['currency']==ccy and h['recipient_entity']==policy['audiences']['internal']['recipient_entity']:hist[h['subject']].add(h['fact'])
    for inn,fi,si in opts['internal']:
        for ext,fe,se in opts['external']:
            if not ext<=inn:continue
            if same:
                both=defaultdict(set)
                for sub,fact in fi|fe:both[sub].add(fact)
                if any(any(set(rule)<=vals|hist[sub] for rule in policy['forbidden_combinations']) for sub,vals in both.items()):continue
            u=_utility(policy,ccy,{'internal':inn,'external':ext});
            if best is None or u>best:best=u;choice={'internal':(inn,si),'external':(ext,se)}
    return best,choice


def catalogue_optima(policy):
    out={};value={}
    for ccy in CURRENCIES:
        offers=sorted(k for k,v in policy['offers'].items() if v['currency']==ccy);best=None;tied=[]
        for size in range(policy['caps'][ccy]+1):
            for co in combinations(offers,size):
                utility,_=_best(policy,ccy,co);objective=(utility,-size)
                if best is None or objective>best:best=objective;tied=[]
                if objective==best:tied.append(list(co))
        out[ccy]=tied;value[ccy]=best
    return out


def resolve_v9(policy,requests):
    actual=_requests(requests);reports={};selections={c:_best(policy,c,actual)[1] for c in CURRENCIES}
    for role in ROLES:
        audience=policy['audiences'][role];sections=policy['sections'][role];ref={s:[] for s in sections};schedules={};certs=[]
        for ccy in CURRENCIES:
            items,ss=selections[ccy][role];schedules[ccy]={k:policy['items'][k]['amount'] for k in sorted(items)};certs+=list(ss)
        for k,r in policy['items'].items():
            award=schedules[r['currency']].get(k,0);state='CERTIFIED' if award else 'SOURCE HOLD' if not r['eligible'][role] else 'CERTIFICATION HOLD'
            ref['Decision register'].append([k,state,str(award),r['required'][role]])
            if role=='internal':ref['Source reconciliation'].append([r['folio'],str(r['face']),str(r['basis']),str(r['amount']),r['native']]);
        totals={c:sum(v.values()) for c,v in schedules.items()};summary=(f"{audience['recipient']}, {policy['cutoff']} final cut. Certified allocations are USD {totals['USD']/100:,.2f} and EUR {totals['EUR']/100:,.2f}. Held items remain on the review docket.")
        reports[role]=dict(audience=audience,schedules=schedules,chosen_certificates=sorted(certs),title=policy['titles'][role],summary=summary,sections=sections,reference=ref,totals=totals)
    return dict(reports=reports,chosen_offers={c:sorted(o for o in actual if o in policy['offers'] and policy['offers'][o]['currency']==c) for c in CURRENCIES})
