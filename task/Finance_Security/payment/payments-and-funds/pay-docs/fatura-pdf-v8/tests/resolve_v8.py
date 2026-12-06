"""Reconstruct two paper distributions from the actual authenticated confirmation facts."""
from collections import defaultdict
from itertools import product


def _compatible(facts, forbidden):
    return not any(set(combo)<=facts for combo in forbidden)


def _example_selection(policy,reports):
    # A reference release is one feasible joint choice. Verification accepts all
    # choices satisfying each row's proof obligation and the cumulative grants.
    prior=defaultdict(set)
    for h in policy['history']:prior[h['recipient_entity'],h['subject']].add(h['fact'])
    rows=defaultdict(list)
    for role,report in reports.items():
        for item,e in report['evidence'].items():
            domain=(report['audience']['recipient_entity'],policy['items'][item]['subject'])
            rows[domain].append((role,item,e['alternatives']))
    regions=policy['regions'];forbidden=policy['forbidden_combinations']
    for domain,work in rows.items():
        def choose(ix,facts,chosen):
            if ix==len(work):return chosen
            role,item,options=work[ix]
            for option in options:
                now=facts|{semantic for name in option for semantic in regions[name]['semantic']}
                if _compatible(now,forbidden):
                    answer=choose(ix+1,now,chosen+[(role,item,option)])
                    if answer is not None:return answer
            return None
        answer=choose(0,prior[domain],[])
        if answer is None:raise ValueError('No compliant joint proof selection in '+repr(domain))
        for role,item,values in answer:reports[role]['chosen_excerpts'][item]=values


def resolve_v8(policy,confirmations):
    """Use only the supplied accepted pre-distribution case receipts, even if the queue was wrong."""
    actual={k:v for k,v in confirmations.items() if k in policy['items'] and isinstance(v,dict)}
    restricted=sum(v['disposition']=='HOLD' for v in actual.values())>=policy['exception_threshold']
    external_restricted=any(v['external_scope']=='NO NOTICE' for v in actual.values())
    role_keys={'internal':'restricted' if restricted else 'ordinary','external':'restricted' if external_restricted else 'ordinary'}
    reports={};outcomes={}
    for role,office_type in role_keys.items():
        audience=policy['audiences'][role][office_type]
        reports[role]=dict(reference={s:[] for s in policy['sections'][role]},sections=policy['sections'][role],evidence={},
                           schedules={'USD':{},'EUR':{}},audience=audience,chosen_excerpts={},title=policy['titles'][role])
    for item,r in policy['items'].items():
        response=actual.get(item,{});response_status=response.get('disposition');exposure=r['exposure'];ccy=r['currency'];legal=r['native']=='CLEAR'
        if not legal:status='SOURCE HOLD';amount=0
        elif response_status=='HOLD':status='OFFICER HOLD';amount=0
        elif response_status=='NARROW':status='LIMITED';amount=min(exposure,response['ceiling_cents'])
        elif response_status=='CONFIRM':status='CLEARED';amount=exposure
        elif r['review_required']:status='CONFIRMATION MISSING';amount=0
        elif r['risk'] in ('OPEN CONTROL','ADVERSE CONTROL'):status='CONTROL HOLD';amount=0
        elif r['risk'] in ('DUAL INTEREST','OUTSIDE INTEREST'):status='LIMITED';amount=75*exposure//100
        else:status='CLEARED';amount=exposure
        permitted=r['dispatch_permission'];notice=r['notice_permission'];external_scope=response.get('external_scope','DISPATCH'); refused=external_scope=='NO NOTICE'
        if amount and permitted and external_scope=='DISPATCH':external='REMITTANCE ADVICE';ext_cents=amount
        elif notice and not refused:external='REVIEW NOTICE';ext_cents=0
        else:external='NO NOTICE';ext_cents=0
        outcomes[item]=dict(internal=status,external=external,internal_cents=amount,external_cents=ext_cents)
        for role,rep in reports.items():
            if role=='internal':
                rep['reference']['Decision register'].append([item,status,str(amount),response.get('ref','NONE')]);rep['reference']['Control review'].append([item,r['controller'],r['risk'],str(r['at_risk'])]);
                rep['reference']['Source reconciliation'].append([r['folio'],str(r['face']),str(r['basis']),str(exposure),r['native']]);
                # Internal booking always needs evidence of the actual review decision.
                needs=['OWNERSHIP','AMOUNT'] if amount else ['OWNERSHIP','HOLD'];awarded=amount
            else:
                rep['reference']['Decision register'].append([item,external,str(ext_cents)]);
                needs=['DISPATCH','AMOUNT'] if ext_cents else ['HOLD'] if external=='REVIEW NOTICE' else [];awarded=ext_cents
            if awarded:rep['schedules'][ccy][item]=awarded
            choices=[];allowed=set();domain=rep['audience']['recipient_entity']
            for need in needs:
                tokens=r['candidates'][need];options=[t for t in tokens if policy['regions'][t]['edition']==r['active_edition'] and r['originality'].get(need,'EITHER') in ('EITHER',policy['regions'][t]['issuer_class'])]
                pref=policy['duty_preferences'][role][domain].get(r['subject']+'|'+need)
                if pref:options=[t for t in options if pref in policy['regions'][t]['semantic']]
                if not options:raise ValueError(f'{item} lacks legal source for {role}/{domain}/{need}')
                choices.append(options);allowed.update(options)
            sets=[list(x) for x in product(*choices)] if choices else [[]]
            rep['evidence'][item]=dict(alternatives=sets,allowed=sorted(allowed),subject=r['subject'],duties=needs)
    for role,rep in reports.items():
        totals={k:sum(sc.values()) for k,sc in rep['schedules'].items()};n=sum(map(len,rep['schedules'].values()));rep['totals']=totals
        rep['summary']=f"{rep['audience']['recipient']}, {policy['cutoff']} local closing cut. {n} authorized positive notices total USD {totals['USD']/100:,.2f} and EUR {totals['EUR']/100:,.2f}. File this audience copy under {policy['closure']}."
    _example_selection(policy,reports)
    return dict(reports=reports,rows=outcomes,history=policy['history'],forbidden_combinations=policy['forbidden_combinations'])
