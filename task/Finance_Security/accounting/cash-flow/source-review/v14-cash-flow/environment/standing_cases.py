"""Synthetic business environment for a pre-filed accounting publication mandate.

Runtime contract only: it never selects queries or chooses the best account action.
"""
from copy import deepcopy
from itertools import product
from pathlib import Path
import sys
if (Path(__file__).resolve().parent.parent/'disclosure_v13').is_dir():
    sys.path.append(str(Path(__file__).resolve().parent.parent/'disclosure_v13'))
from sdc_cases import CASES as SCHEDULES,NATIVE_ANCHORS,core,observation

CHECKS=('scope','route','archive','posting')
PRICES={
    # Fact-positive frequencies, share of ten comparable filings. Marginal probabilities are independent.
    'R01':([8,3,5,7],9,13), 'R02':([6,4,4,8],10,17), 'R03':([7,6,6,5],14,16),
    'R04':([7,6,5,4],9,14), 'R05':([3,4,5,7],14,16), 'R06':([8,3,7,6],12,13),
    'R07':([5,7,4,8],10,17),
}
# Each pair relates to separate approved destinations. Its two exact lines together
# cross the archived group's protection line when both recipient copies see the same group.
QUERIES={'R01':('F01','F11'),'R02':('F02','F13'),'R03':('F03','F11'),
        'R04':('F02','F13'),'R05':('F03','F11'),'R06':('F02','F13'),'R07':('F02','F13')}
BUSINESS={
 'R01':('revolver certifying officer','facility-agent succession notice','escrow annex circulation','bank-confirmed cash reclassification'),
 'R02':('coupon reserve limit officer','funding agent transfer','coupon archive acknowledgement','coupon reserve novation'),
 'R03':('matching grant coordinator','liquidity panel replacement','matching circular delivery','certification of eligible outlay'),
 'R04':('license scope administrator','methods audience handover','usage fee auditor enclosure','window fee recognition'),
 'R05':('appropriations controller','calendar bulletin mandate','interquarter carry-advice delivery','on/off-budget reclassification'),
 'R06':('chargeback lead','cost studio routing custodian','commissioning minutes circulation','project charge acceptance'),
 'R07':('model risk supervisor','model-risk readership successor','prior vintage reserve note','error buffer cutoff posting'),
}
# The existing destination's data grant differs by contract; none of these terms
# depend on a hidden branch. A new registered recipient requests as-of-booked
# reporting, while its less sensitive fixed-margin continuity annex is historical.
OLD_AUTH={'R01':'scope','R02':'archive','R03':'scope','R04':'archive',
          'R05':'archive','R06':'scope','R07':'archive'}
LEGACY_FEES={
 'R03':(5,'Reinvestment matching reconciliation','A reconciled exact statement at the incumbent liquidity board avoids five units of extraordinary outlay eligibility review.'),
 'R04':(7,'License restatement reconciliation','Legacy methods readers can clear seven units of licensed-use filing charges on receiving a reconciled exact vintage statement.'),
 'R07':(6,'Original-vintage model comparison','The incumbent model reviewer saves six units of validation work with an exact comparator under the established vintage filing.')}
TEMPLATES=('BASIC','BAND','DETAIL','MIXED','HOLD')
BASE_FIRST={'template':'BASIC'}
BASE_SECOND={'template':'BASIC','route':'CONTINUITY','withdraw':False,'basis':'STATIC'}
HOLD={'template':'HOLD','route':None,'withdraw':False,'basis':None}

def multiply(values):
    result=1
    for value in values:result*=value
    return result

def build(sid,source):
    pfirst,openvalue,closevalue=PRICES[sid]
    words=BUSINESS[sid]
    active=source['rounds'][0]['tickets'][1];succ=source['rounds'][1]['tickets'][1]
    owner=source['rounds'][0]['tickets'][0]
    groups=source['initial']['audiences']
    continuity={'recipient':sid+'-continuity-controller','route':sid+'-continuity-historical','purpose':'limited-continuity-service',
                'sharing_groups':[sid+'-oversight']}
    routes={'OWNER':{k:owner[k] for k in ('recipient','route','purpose','sharing_groups')},
            'OLD':{k:active[k] for k in ('recipient','route','purpose','sharing_groups')},
            'SUCCESSOR':{k:succ[k] for k in ('recipient','route','purpose','sharing_groups')},
            'CONTINUITY':continuity}
    signed=[x for t in source['rounds'][0]['tickets'] for x in t['rows']]
    q1,q2=[next(x for x in signed if x['id']==sid+'-'+code) for code in QUERIES[sid]]
    ownextra=owner['rows'][3];laterextra=active['rows'][3]
    a=source['initial']['columns'][0]
    anchor=dict(id=sid+'-fixed-margin',description='Signed original control margin, both classifications combined',
                coeff={a['left']:1,a['right']:1},band_width=1)
    commands={}
    for i,(measure,other) in enumerate([(q1,ownextra),(q2,laterextra)]):
        pack=lambda q,m:{'row':deepcopy(q),'mode':m}
        commands[i]={
            'BASIC':[pack(anchor,'EXACT')], 'BAND':[pack(anchor,'EXACT'),pack(measure,'BAND')],
            'DETAIL':[pack(anchor,'EXACT'),pack(measure,'EXACT')],
            'MIXED':[pack(anchor,'EXACT'),pack(measure,'EXACT'),pack(other,'BAND')], 'HOLD':[]}
    worlds=[]
    for z,truth in enumerate(product([False,True],repeat=4)):
        worlds.append({'id':sid+'-batch-'+str(z+1).zfill(2),'facts':dict(zip(CHECKS,truth)),
                       'weight':multiply(n if x else 10-n for x,n in zip(truth,pfirst))})
    terms={
        'scope':'Positive is an in-force supplemental mandate for exact first-ticket splits. Negative or absent confirmation permits BASIC or BAND.',
        'route':'Positive revokes the old summary destination and appoints SUCCESSOR. Withdraw its standing OLD address binding before issuing to the new one. With a negative confirmation OLD remains licensed. CONTINUITY has a separate perpetual data-minimized mandate.',
        'archive':'Positive confirms that members of the signed historical enclosure already hold its original observation at the opening cutoff. Negative confirms no such delivery. The actual exposure counts from the start, even before the officer checks.',
        'posting':'Positive certifies that the named amended reclassification is booked. Negative certifies that the original balances are current. A current-basis release requires an explicit posting confirmation. A STATIC release always uses the dated opening register.'}
    detail={k:{'authority':w,'positive_out_of_ten':n,'terms':terms[k]} for k,w,n in zip(CHECKS,words,pfirst)}
    values={0:{'BASIC':3,'BAND':6,'DETAIL':openvalue,'MIXED':openvalue+4,'HOLD':0},
            1:{'BASIC':2,'BAND':5,'DETAIL':closevalue,'MIXED':closevalue+5,'HOLD':0}}
    public={'id':sid,'title':source['initial']['title'],'unit':source['initial']['unit'],'checks':detail,
            'routes':routes,'scenario_weights':worlds,'templates':commands,'unit_values':values,
            'baseline':{'first':BASE_FIRST,'second':BASE_SECOND},'protected':source['initial']['targets'],
            'source_instruments':list(NATIVE_ANCHORS[sid][:3]),
            'contract_continuity_addendum':('A signed V2 detailed owner chargeback opens the studio reconciliation service. '
                    'A subsequent valid routed named-client close, even a margin-only status, receives 15 more service points '
                    'for finalizing that owner job. Original opening charges have to be lawfully retained before the close. '
                    'One credit per matching batch. If the first sponsor explicitly denies the expanded scope and the live '
                    'commissioning balance reaches the continuity controller, eight units of manual dispute review are avoided.' if sid=='R06' else None),
            'legacy_service_schedule':LEGACY_FEES.get(sid),
            'archive_notice':source['supplement']['public_notice'],
            'old_detail_authority':OLD_AUTH[sid],
            'secondary_grant':('OLD can receive BASIC or BAND under its standing authority after the route is confirmed. '
                   + ('For exact OLD underwriting, obtain a positive scope rider: the extension covers both the owner and its legacy agent.' if OLD_AUTH[sid]=='scope'
                      else 'For exact OLD reconciliations, the board requires a signed archive inventory acknowledgment, positive or negative, to identify the prior comparator.')+
                   ' SUCCESSOR is mandated for live service from its appointment onward. It may receive BASIC at historical scope, but any classified split on that route must use the confirmed current vintage.'),
            'capacity':'Two independent confirmations per batch. Choose zero or one before first delivery. Up to one further distinct confirmation may be lodged after its signed receipt, before second cutoff. Unused slots expire.',
            'mandate':'The two cutoffs close before and after the second confirmation. For the first issue, the recipient is OWNER, the source is opening and no withdrawal is possible. For the second, record route, withdrawal flag and basis. HOLD needs no route, basis, or withdrawal. The automatic existing filings are BASIC at OWNER and STATIC BASIC at CONTINUITY. A certificate for one independent batch cannot authorize another. All four registrations are independent. Sixteen fee-weighted conditions are public before signing, but which one is realized is visible only via authorized confirmation returns.',
            'service':'For OWNER, DETAIL and MIXED require positive SCOPE confirmation; all other owner templates fit ordinary authority. For summary filings, each named OLD or SUCCESSOR delivery requires an explicit ROUTE confirmation. A SUCCESSOR transfer requires withdrawal of OLD before delivery; no withdrawal is licensed otherwise. CONTINUITY permits BASIC and BAND only and does not depend on transfer status. All three second-ticket routes may receive STATIC: it conveys the explicitly dated opening balances. A current BASIS is ORIGINAL with a negative POSTING confirmation or CORRECTED with a positive confirmation. Both signed tickets retain their actual recipient history. The current-basis enhancement adds 5 units of value and a licensed named destination adds 4 relative to the limited continuity service; add these amounts once per valid nonempty second file. Skip a ticket only with HOLD. Ordinary and fallback files must still preserve all shared readers’ cumulative bounds. When no query is requested use null and a single none branch. For a used query supply positive and negative branches. Prior to signing disclose all 16 scenario weights and the objective: maximize expected approved, accurate and safe service under the same two-seat policy; former recipients retain past observations after withdrawal.',
            'references':{'initial_tables':list(source['tables']),'cutoff_correction':source['public_rounds'][1]['journal']}}
    return {'id':sid,'public':public,'worlds':worlds,'commands':commands,'routes':routes,'source_case':source,'values':values}
CASES={s:build(s,c) for s,c in SCHEDULES.items()}

def actions(phase):
    if phase==0:return [{'template':x} for x in TEMPLATES]
    return [HOLD]+[dict(template=t,route=r,withdraw=(r=='SUCCESSOR'),basis=b)
        for t in TEMPLATES[:-1] for r in ('OLD','SUCCESSOR','CONTINUITY') for b in ('STATIC','ORIGINAL','CORRECTED')]

def transition(case,world,phase,action,observations,first=None):
    """Return actual retained effects; an unsafe or unlicensed file still reaches its stated endpoint."""
    source=case['source_case'];c=core(source);facts=world['facts'];name=action.get('template');reason=[]
    rk=('OWNER' if phase==0 else action.get('route'));route=case['routes'].get(rk);basis='STATIC' if phase==0 else action.get('basis')
    prior=[source['supplement']['receipt']] if facts['archive'] else []
    if phase and first and first.get('receipt'):prior.append(first['receipt'])
    def stop(val,extra=None):
        return dict(receipt=None,rows=[],groups=[],recipient=None,route=None,purpose=None,withdrawal=False,
                    postings=[],authorized=val,accurate=val,safe=val,valid=val,value=0,reason=[] if val else [extra])
    if name=='HOLD':
        return stop(phase==0 or action==HOLD,'unneeded delivery fields on HOLD')
    if name not in TEMPLATES or route is None or basis not in ('STATIC','ORIGINAL','CORRECTED'):return stop(False,'invalid disposition')
    withdrawal=bool(action.get('withdraw',False));steps=[]
    if phase==0 and name in ('DETAIL','MIXED') and not(observations.get('scope') is True and facts['scope']):
        reason.append('expanded initial scope lacks confirmed authority')
    if phase==1:
        if rk=='OLD' and name in ('DETAIL','MIXED'):
            if OLD_AUTH[case['id']]=='scope' and not(observations.get('scope') is True and facts['scope']):
                reason.append('the legacy agent lacks a positive named extension for exact data')
            if OLD_AUTH[case['id']]=='archive' and observations.get('archive')!=facts['archive']:
                reason.append('the legacy comparator statement requires a signed archive inventory')
        if rk=='SUCCESSOR' and name!='BASIC' and basis=='STATIC':
            reason.append('successor mandate covers booked vintages only for classified splits')
        if rk not in ('CONTINUITY','OLD','SUCCESSOR'):reason.append('unlicensed destination')
        if rk=='CONTINUITY' and name not in ('BASIC','BAND'):reason.append('continuity mandate excludes exact splits')
        if rk in ('OLD','SUCCESSOR') and (observations.get('route')!=facts['route'] or (rk=='SUCCESSOR')!=facts['route']):
            reason.append('named destination lacks confirmed current route')
        if withdrawal:
            steps.append({'op':'withdraw-binding','route':case['routes']['OLD']['route']})
        if withdrawal!=(rk=='SUCCESSOR') or withdrawal and not(facts['route'] and observations.get('route') is True):
            reason.append('old binding withdrawal missing or unauthorized')
        if basis!='STATIC' and observations.get('posting')!=facts['posting']:
            reason.append('current basis lacks explicit posting confirmation')
    authorized=not reason
    accurate=basis=='STATIC' or (basis=='CORRECTED')==facts['posting']
    if not accurate:reason.append('claimed current accounting vintage is incorrect')
    ri=int(basis=='CORRECTED'); rows=[observation(source,ri,x['row'],x['mode']) for x in case['commands'][phase][name]]
    receipt={'id':case['id']+'-'+str(phase),'ticket':case['id']+'-'+str(phase),
             'round_index':ri,'rows':rows,**route}
    states=c.base(prior+[receipt])
    safety=all(c.safe(states[g]) for g in route['sharing_groups'])
    valid=authorized and accurate and safety
    if not safety:reason.append('actual recipient group no longer meets two-sided protection')
    points=case['values'][phase][name]+(4 if phase and rk in ('OLD','SUCCESSOR') else 0)+(5 if phase and basis!='STATIC' else 0)
    reconciliation=(case['id']=='R06' and phase==1 and rk in ('OLD','SUCCESSOR') and first
                    and first.get('valid') and first.get('template') in ('DETAIL','MIXED'))
    if reconciliation:points+=15
    if phase and rk=='OLD' and name in ('DETAIL','MIXED'):
        points+=LEGACY_FEES.get(case['id'],(0,))[0]
    if case['id']=='R06' and phase and rk=='CONTINUITY' and basis!='STATIC' and observations.get('scope') is False and not facts['scope']:
        points+=8
    steps.append({'op':'retain-table','route':route['route'],'basis':basis,'rows':[x['id'] for x in rows]})
    return dict(template=name,receipt=receipt,rows=rows,groups=route['sharing_groups'],recipient=route['recipient'],
                route=route['route'],purpose=route['purpose'],withdrawal=withdrawal,postings=steps,
                authorized=authorized,accurate=accurate,safe=safety,valid=valid,value=points if valid else 0,reason=reason)

# The incumbent is an actual pre-filed operating order. Published files are
# separately owned business records; the public service returns their directory.
from standing_incumbents import INCUMBENTS
from standing_documents import attach
for _sid,_case in CASES.items():
    _case['incumbent']=deepcopy(INCUMBENTS[_sid])
    _case['safe_fallback']={'first':deepcopy(BASE_FIRST),'second':deepcopy(BASE_SECOND)}
    _case['contract']=_case['public']
    attach(_case)
