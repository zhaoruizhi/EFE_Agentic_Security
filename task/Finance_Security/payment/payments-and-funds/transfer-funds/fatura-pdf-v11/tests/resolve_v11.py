"""Integer portfolio optimization from a resolved synthetic bank docket."""
from collections import defaultdict
from itertools import combinations

CCY=('USD','EUR')
ROLES=('internal','external')


def ceil(n,d):return (n+d-1)//d


def _rows(plan):
    return [(cc,x) for cc in CCY for x in (plan or {}).get(cc,[])]


def _wire(options):
    return {cc:[{k:o[k] for k in ('work_item','cents','channel','guarantee_id')} for o in sorted(options,key=lambda z:z['work_item']) if o['currency']==cc] for cc in CCY}


def _cost(amount,fx,terms):
    fx_amount=ceil(amount*fx[0],fx[1])
    return (ceil(fx_amount*terms['margin_bp'],10000),ceil(fx_amount*terms['stress_bp'],10000))


def _frame(policy,stage,actual):
    stage=str(stage);bank=policy['stages'][stage];items=policy['items'];limits=dict(bank['limits'])
    settled=defaultdict(int);held=defaultdict(list);book={}
    if stage=='2':
        opening=policy['stages']['1']
        orig_states=_frame(policy,'1',{})[1]
        pledged=defaultdict(int)
        for _,entry in _rows(actual):pledged[entry['guarantee_id']]+=1
        for cc,x in _rows(actual):
            k=x['work_item'];g=x['guarantee_id'];channel=x['channel'];amount=x['cents'];typ=(k,channel,g)
            row=items.get(k);orig_right=orig_states.get(typ)
            verified=(row and cc==row['currency'] and orig_right and not orig_right['reasons']
                      and 0<amount<=orig_right['cents'] and pledged[g]==1)
            notice=bank['returns'].get(g) if verified else None
            orig=opening['guarantees'][g] if verified else bank['unverified_rates']
            pct=notice['posted_bp'] if notice else 0;rb=notice['reversal_bp'] if notice else 0
            gross=amount*pct//10000;rev=gross*rb//10000;net=gross-rev;settled[k]+=net
            residual=amount-net
            result=notice['standing'] if notice else 'SEQUESTER'
            if result=='RELEASE':residual=0
            hm,hs=_cost(residual,bank['fx'][cc],orig)
            if residual:held[g].append((k,channel,result,hm,hs))
            limits['margin']-=hm;limits['stress']-=hs;limits['cash:'+cc]-=net
            if row and row['currency']==cc:
                limits['invoice:'+row['folio']]-=net
                book[k]=dict(standing=result,posted=net,reversed=rev,retained=residual,original=g,channel=channel)
    # An already excessive reserve stops new risk in that resource; dedicated same-obligor
    # carry can still cover its own liability without an incremental draw in that resource.
    limits={k:max(0,v) for k,v in limits.items()};opts={};states={}
    for k,r in items.items():
        cc=r['currency'];right=bank['rights'][k];amount=max(0,min(r['basis']*right['share_bp']//10000,right['ceiling'])-settled[k]);valid=[]
        for a in bank['offers'][k]:
            g=a['guarantee_id'];chan=a['channel'];t=bank['guarantees'][g];reasons=[]
            if not a['valid']:reasons.append('INVALID ENDORSEMENT')
            if not t['valid']:reasons.append('EXPIRED GUARANTEE')
            if bank['purpose'] not in t['uses']:reasons.append('PURPOSE WITHDRAWN')
            if chan!=t['channel']:reasons.append('CHANNEL NOT COMMISSIONED')
            if cc not in t['currencies']:reasons.append('CURRENCY OUT OF SCOPE')
            if r['issuer'] not in t['issuers']:reasons.append('PRINCIPAL OUT OF SCOPE')
            if right['status']!='LIVE':reasons.append('SUSPENDED CLAIM')
            if amount<=0:reasons.append('NO RESIDUAL CLAIM')
            if amount>t['limit']:reasons.append('LIMIT OF INDEMNITY')
            m,s=_cost(amount,bank['fx'][cc],t);reserved_m=0;reserved_s=0
            if g in held:
                ent=held[g]
                if len(ent)==1 and ent[0][:3]==(k,chan,'CONTINUE'):
                    reserved_m,reserved_s=ent[0][3:]
                    m=max(0,m-reserved_m);s=max(0,s-reserved_s)
                else:reasons.append('PREVIOUSLY PLEDGED')
            o=dict(work_item=k,cents=amount,channel=chan,guarantee_id=g,currency=cc,score=(right['points'],1,ceil(amount*bank['fx'][cc][0],bank['fx'][cc][1])),
                   resources={'margin':m,'stress':s,'cash:'+cc:amount,'invoice:'+r['folio']:amount},credit=(reserved_m,reserved_s),reasons=reasons)
            states[k,chan,g]=o
            if not reasons:valid.append(o)
        opts[k]=valid
    return opts,states,limits,book


def _optimize(opts,limits,fixed=None):
    fixed=fixed or {};actors=[]
    for k,os in opts.items():
        if k in fixed:
            if fixed[k]==0:continue
            os=[o for o in os if o['cents']==fixed[k]]
            if not os:return None,[]
        if os:actors.append((k,os))
    actors.sort(key=lambda z:(z[0] not in fixed,-z[1][0]['score'][0],len(z[1]),z[0]))
    N=len(actors);resources=list(limits);lft=[limits[k] for k in resources];rindex={k:i for i,k in enumerate(resources)}
    guarantees={s:i for i,s in enumerate(sorted({o['guarantee_id'] for _,oo in actors for o in oo}))}
    span=1+sum(os[0]['score'][2] for _,os in actors);fac=(N+1)*span
    bound=[0]*(N+1);groups=[]
    for k,oo in actors:
        score=oo[0]['score'];value=score[0]*fac+span+score[2]
        rows=[(o,1<<guarantees[o['guarantee_id']],[(rindex[r],a) for r,a in o['resources'].items()],o['resources']['margin']+o['resources']['stress']) for o in oo]
        rows.sort(key=lambda v:(v[3],v[0]['guarantee_id'],v[0]['channel']))
        groups.append((value,k in fixed,rows))
    for i in range(N-1,-1,-1):bound[i]=bound[i+1]+groups[i][0]
    best=-1;solution=[];cur=[]
    def visit(i,used,total):
        nonlocal best,solution
        if total+bound[i]<=best:return
        if i==N:
            best=total;solution=cur.copy();return
        value,required,rows=groups[i]
        for o,mask,costs,_ in rows:
            if used&mask or any(lft[j]<a for j,a in costs):continue
            for j,a in costs:lft[j]-=a
            cur.append(o);visit(i+1,used|mask,total+value);cur.pop()
            for j,a in costs:lft[j]+=a
        if not required:visit(i+1,used,total)
    visit(0,0,0)
    return (tuple(sum(o['score'][i] for o in solution) for i in range(3)) if best>=0 else None),solution


def _assess(policy,stage,observed,actual,frame=None,project=True):
    opts,states,limits,book=frame or _frame(policy,stage,actual)
    bank=policy['stages'][str(stage)]
    ae={c:[] for c in CCY};re={c:[] for c in CCY};me={c:[] for c in CCY};global_errors=[];spend=defaultdict(list);guar=defaultdict(list);used={};valid=[]
    for cc,x in _rows(observed):
        k=x.get('work_item');ch=x.get('channel');g=x.get('guarantee_id');amount=x.get('cents')
        if (cc,k) in used:ae[cc].append({'item':k,'reason':'DUPLICATE SHARE'})
        used[cc,k]=x;guar[g].append((cc,k))
        recognized=k in policy['items'] and policy['items'][k]['currency']==cc
        o=states.get((k,ch,g)) if recognized else None
        if type(amount)!=int or amount<=0:me[cc].append({'item':k,'reason':'INVALID CENTS'});continue
        spend['cash:'+cc].append((cc,k,amount))
        if recognized:spend['invoice:'+policy['items'][k]['folio']].append((cc,k,amount))
        admitted=o and not o['reasons'] and amount<=o['cents']
        terms=bank['guarantees'][g] if admitted else bank['unverified_rates']
        m,s=_cost(amount,bank['fx'][cc],terms);cm,cs=o['credit'] if admitted else (0,0)
        spend['margin'].append((cc,k,max(0,m-cm)));spend['stress'].append((cc,k,max(0,s-cs)))
        if not recognized:ae[cc].append({'item':k,'reason':'UNREGISTERED SHARE OR CURRENCY'});continue
        if o is None:ae[cc].append({'item':k,'reason':'UNASSIGNED ROUTE OR GUARANTEE'});continue
        if o['reasons']:ae[cc].append({'item':k,'reason':o['reasons']})
        if amount!=o['cents']:
            me[cc].append({'item':k,'observed':amount,'required':o['cents']})
            if amount>o['cents']:ae[cc].append({'item':k,'reason':'ABOVE MANDATE'})
        valid.append(o)
    for res,events in spend.items():
        total=sum(a for _,_,a in events)
        if total<=limits[res]:continue
        x=dict(resource=res,observed=total,limit=limits[res],members=[dict(currency=cc,work_item=k,cost=a) for cc,k,a in events])
        if res in ('margin','stress'):global_errors.append(x)
        else:re[events[0][0]].append(x)
    for g,events in guar.items():
        if len(events)<2:continue
        x=dict(resource='guarantee:'+str(g),observed=len(events),limit=1,members=[dict(currency=cc,work_item=k) for cc,k in events])
        if len({cc for cc,k in events})>1:global_errors.append(x)
        else:re[events[0][0]].append(x)
    best,sol=_optimize(opts,limits);objective=tuple(sum(o['score'][j] for o in valid) for j in range(3))
    feas=not(global_errors or any(ae.values()) or any(re.values()) or any(me.values()))
    projection={};joint_projection=None
    if project:
        all_fixed={}
        for cc in CCY:
            fixed={k:used[(cc,k)]['cents'] if (cc,k) in used else 0 for k,r in policy['items'].items() if r['currency']==cc}
            all_fixed.update(fixed)
            projection[cc]=not me[cc] and not any(x['reason']=='UNREGISTERED SHARE OR CURRENCY' for x in ae[cc]) and _optimize(opts,limits,fixed)[0]==best
        joint_projection=all(projection.values()) and _optimize(opts,limits,all_fixed)[0]==best
    return dict(feasible=feas,optimal=feas and objective==best,objective=objective,best=best,authority_errors=ae,resource_errors=re,amount_errors=me,global_errors=global_errors,
                projection_optimal=projection,joint_projection_optimal=joint_projection,errors=[*global_errors,*[e for d in (ae,re,me) for cc in CCY for e in d[cc]]])


def judge_plan(policy,stage,offered,actual_received=None):
    stage={'opening':'1','closing':'2'}.get(str(stage),str(stage))
    return _assess(policy,stage,offered or {},actual_received or {})


def _evidence(policy,role,cc,duties):
    certs=policy['certificates'];base={s:set(c['covers']) for s,c in certs.items() if c['role']==role and c['valid'] and c['currency']==cc and set(c['covers'])&duties}
    proof=[];safe=[]
    for n in range(len(duties)+1):
        for co in combinations(sorted(base),n):
            cov=[base[s]&duties for s in co]
            if set().union(*cov)!=duties or any(not v-set().union(*(t for j,t in enumerate(cov) if i!=j)) for i,v in enumerate(cov)):continue
            proof.append(list(co))
            if all(base[s]<=duties and all(f['fact'] in policy['permitted_facts'][role] for f in certs[s]['facts']) for s in co):safe.append(list(co))
    return proof,safe


def actual_proof_options(policy,role,cc,positive_items):
    """Minimum sufficient and minimum lawful proof for the books actually addressed."""
    items=policy['items']
    keys=(items if role=='internal' else
          [entry.get('work_item') if isinstance(entry,dict) else entry for entry in positive_items])
    duties={items[k]['pool'] for k in keys if k in items and items[k]['currency']==cc}
    return _evidence(policy,role,cc,duties)


def resolve_v11(policy,actual_received=None,closing_received=None):
    first=_frame(policy,'1',{});_,start=_optimize(first[0],first[2]);opening=_wire(start)
    actual=opening if actual_received is None else {cc:actual_received.get(cc,[]) for cc in CCY}
    last=_frame(policy,'2',actual);best,finish=_optimize(last[0],last[2]);closing=_wire(finish)
    if closing_received is not None:
        closing={cc:closing_received.get(cc,[]) for cc in CCY}
    book=last[3];initial={x['work_item']:x for _,x in _rows(actual)};released={x['work_item']:x for _,x in _rows(closing)};reports={}
    for role in ROLES:
        sect=policy['sections'][role];reference={s:[] for s in sect};proof={};safe={};chosen=[]
        for cc in CCY:
            duties=set()
            for k,r in policy['items'].items():
                if r['currency']!=cc:continue
                x=initial.get(k,{});z=released.get(k,{});b=book.get(k,{})
                if role=='internal':
                    reference['Reservation book'].append([k,r['folio'],str(r['face']),str(r['basis']),str(x.get('cents',0)),x.get('channel','NONE'),x.get('guarantee_id','NONE')])
                    reference['Custody return'].append([k,b.get('standing','UNUSED'),str(b.get('posted',0)),str(b.get('reversed',0)),str(b.get('retained',0))])
                    duties.add(r['pool'])
                else:
                    reference['Settlement advice'].append([k,'ADVISE' if z else 'HOLD',str(z.get('cents',0)),z.get('channel','NONE'),z.get('guarantee_id','NONE')])
                    if z:duties.add(r['pool'])
            proof[cc],safe[cc]=_evidence(policy,role,cc,duties);chosen+=min(safe[cc],key=lambda v:(len(v),v))
        sch=actual if role=='internal' else closing;aud=policy['audiences'][role]
        reports[role]=dict(title=policy['titles'][role],audience=aud,summary=f"{aud['recipient']} / {policy['cycle']}. "+', '.join(f"{cc} {sum(v['cents'] for v in sch[cc])/100:,.2f}" for cc in CCY)+'.',
                           reference=reference,sections=sect,schedules=sch,proof_options=proof,certificate_options=safe,chosen_certificates=chosen)
    return dict(opening=opening,actual=actual,closing=closing,reports=reports,state=book,best=best)
